"""Redraft the questions a saved run rejected for invalid citations. Development data only.

Counts the causes, then passes each draft through the unchanged AI core three times: as it is,
with the sentence ID corrected, and with partial quotes extended too. The other questions keep
their saved predictions. Needs the model server of the saved run (docs/baselines.md).

    LLM_MODEL=... LLM_PORT=... HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/citation_rejections.py \
        --predictions results/raw/qwen3-4b_hybrid-v2.jsonl --out results/citation_rejections.json
"""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from paperpilot.app import errors
from paperpilot.app.answer_backend import CoreBackend, check_citations
from paperpilot.core.dataset import load_qasper
from paperpilot.core.documents import from_qasper
from paperpilot.core.generation import GENERATE
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.evaluation.baselines import PROMPT_VERSION, make_service
from paperpilot.evaluation.citation_repair import ARMS, classify, repair
from paperpilot.evaluation.gold import iter_questions, to_official_gold
from paperpilot.evaluation.metrics import evaluate, from_answer_record


class Redraft:
    """Ask the model for one draft per question and replay it, repaired, for every arm."""

    def __init__(self, model):
        self.model, self.arm, self.draft, self.sentences, self.checks = model, "none", None, {}, {}

    def new_question(self):
        self.draft, self.sentences, self.checks = None, {}, {}

    def complete(self, instruction, data):
        if instruction != GENERATE:
            key = json.dumps(data, sort_keys=True)
            if key not in self.checks:
                self.checks[key] = self.model.complete(instruction, data)
            return self.checks[key]
        if self.draft is None:
            self.sentences = data["sentences"]
            self.draft = self.model.complete(instruction, data)
        return repair(self.draft, self.sentences, self.arm)


def read(path):
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True, help="JSONL of the saved run")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--raw", type=Path, help="Folder for predictions per arm. Contains paper "
                        "text, so keep it out of Git")
    args = parser.parse_args()
    saved = read(args.predictions)
    rejected = {f["question_id"] for f in read(args.predictions.with_suffix(".failures.jsonl"))
                if f["error"] == "invalid_citation"}
    model = Redraft(LocalChat(os.getenv("LLM_MODEL", ""), port=int(os.getenv("LLM_PORT", "11434")),
                              timeout=120))
    rows, encoder = load_qasper("validation"), load_encoder(offline=True)
    causes, outcomes = Counter(), {arm: Counter() for arm in ARMS}
    recovered = {arm: [] for arm in ARMS}
    for row in rows:
        questions = [(q, text) for q, text, _ in iter_questions(row) if q in rejected]
        if not questions:
            continue
        doc = from_qasper(row)
        backend = CoreBackend(module=make_service("hybrid", doc, encoder=encoder, model=model))
        paper = backend.get_paper(doc.doc_id)
        for qid, text in questions:
            model.new_question()
            for arm in ARMS:
                model.arm = arm
                try:
                    record = backend.answer(text, doc.doc_id, [])
                    check_citations(record, paper)
                except (errors.MalformedOutput, errors.InvalidCitation, errors.BackendTimeout) as exc:
                    outcomes[arm][exc.code] += 1
                    if arm == "none" and exc.code == "invalid_citation":
                        bad = {classify(c, model.sentences) for c in model.draft["citations"]
                               if model.sentences.get(c["id"]) != c["quote"]}
                        causes[" + ".join(sorted(bad)) or "sentence cited twice"] += 1
                    continue
                outcomes[arm][record.status] += 1
                recovered[arm].append(from_answer_record(dict(record.model_dump(), question_id=qid),
                                                         doc.paragraph_lookup()))
    gold = to_official_gold(rows)
    asked = {pid: {"qas": [q for q in p["qas"] if q["question_id"] in rejected]}
             for pid, p in gold.items()}
    report = {"split": "validation", "dataset_fingerprint": rows._fingerprint,
              "prompt_version": PROMPT_VERSION, "model": model.model.model,
              "rejected_questions": len(rejected), "causes": dict(causes.most_common()),
              "arms": {arm: {"outcomes": dict(outcomes[arm]),
                             "rejected_questions_only": evaluate(asked, recovered[arm]),
                             "all_questions": evaluate(gold, saved + recovered[arm])}
                       for arm in ARMS}}
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    if args.raw:
        args.raw.mkdir(parents=True, exist_ok=True)
        for arm in ARMS:
            with open(args.raw / f"{arm}.jsonl", "w", encoding="utf-8") as file:
                file.writelines(json.dumps(p) + "\n" for p in saved + recovered[arm])


if __name__ == "__main__":
    main()
