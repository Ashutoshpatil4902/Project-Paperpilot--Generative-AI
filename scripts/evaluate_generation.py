"""Development only. Requires the Part 3 evaluation package from PR #2."""

import argparse
import json

from paperpilot.app.answer_backend import CoreBackend, check_citations
from paperpilot.core.dataset import load_qasper
from paperpilot.core.documents import from_qasper
from paperpilot.core.generation import VERIFY
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.bm25 import tokenize
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.core.service import AnswerService
from paperpilot.evaluation.gold import to_official_paper
from paperpilot.evaluation.metrics import evaluate, from_answer_record


class SentenceBaseline:
    """Diagnostic sentence selection only. Word overlap does not establish entailment."""

    def complete(self, instruction, data):
        if instruction == VERIFY:
            return {"verified": data["answer"] in data["sentences"].values()}
        words = {w for w in tokenize(data["question"]) if len(w) > 3}
        matches = [(len(words.intersection(tokenize(text))), key, text)
                   for key, text in data["sentences"].items() if len(text) <= 1500]
        if not matches or max(matches)[0] < 2:
            return dict(answer_type="unanswerable", status="not_in_paper", answer="", citations=[])
        _, key, text = max(matches, key=lambda match: match[0])
        return dict(answer_type="extractive", status="supported", answer=text,
                    citations=[{"id": key, "quote": text}])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("train", "validation"), default="validation")
    parser.add_argument("--local-llm", action="store_true")
    args = parser.parse_args()
    model = LocalChat.from_env() if args.local_llm else SentenceBaseline()
    encoder = load_encoder()
    rows = load_qasper(args.split)
    gold, predictions, seen = {}, [], set()
    for row in rows:
        doc = from_qasper(row)
        service = AnswerService([doc], workspace_id="development", encoder=encoder, model=model)
        backend = CoreBackend(module=service)
        paper = backend.get_paper(doc.doc_id)
        paragraphs = doc.paragraph_lookup()
        qas = row["qas"]
        for qid, question in zip(qas["question_id"], qas["question"], strict=True):
            if not qid or qid in seen:
                raise ValueError("Missing or repeated question ID")
            seen.add(qid)
            record = backend.answer(question, doc.doc_id, [])
            check_citations(record, paper)
            copy = dict(record.model_dump(), question_id=qid)
            predictions.append(from_answer_record(copy, paragraphs))
        gold[doc.doc_id] = to_official_paper(row)
    print(json.dumps({"split": args.split, "dataset_fingerprint": rows._fingerprint,
                      "provider": type(model).__name__, "papers": len(gold),
                      "metrics": evaluate(gold, predictions)}, indent=2))


if __name__ == "__main__":
    main()
