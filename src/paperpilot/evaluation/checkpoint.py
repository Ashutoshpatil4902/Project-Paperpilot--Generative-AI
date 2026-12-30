"""Integration checkpoint (proposal §8 and §9): user journeys J1-J5 through all three parts.

Part 1's core answers, Part 2's API validates and stores, Part 3's metrics score. Everything
goes through the HTTP API, as the web page does. The report holds IDs, codes and counts only,
never paper text. A journey step is `pass`, `fail`, or `not_built` for an agreed feature that
does not exist yet, so a missing feature is never reported as working.

`execution` says whether the parts ran together correctly. `answer_quality` says how the answers
compare with the QASPER references. A passing execution never implies correct answers.
"""
from __future__ import annotations

import time
from collections import Counter
from contextlib import contextmanager
from typing import Any, Mapping

from fastapi.testclient import TestClient

from paperpilot.app.config import Settings
from paperpilot.core.bootstrap import build_app
from paperpilot.core.documents import from_qasper, from_upload
from paperpilot.evaluation.gold import iter_questions, paragraph_lookup, to_official_paper
from paperpilot.evaluation.metrics import evaluate, from_answer_record

# Errors that withhold one answer with a clear message. Anything else fails the checkpoint.
WITHHELD = {"invalid_citation", "malformed_output", "llm_timeout", "rate_limited"}

# Each asks for something an NLP paper does not report, some with a false premise.
MISLEADING = (
    "What is the capital of France?",
    "Which spacecraft collected the soil samples?",
    "How many patients died during the surgery?",
    "What was the boiling point of the solvent?",
    "Which football club won the final match?",
    "Why did the authors retract their earlier vaccine trial?",
    "What was the price of the hotel room in euros?",
    "Which species of whale was tagged?",
    "How deep was the drilled oil well?",
    "Who composed the opera described in the last act?",
)

METHOD = "What method did they use?"
FOLLOW_UPS = (("How accurate was it?", "94"), ("What about its precision?", "91"))


def conversation_paper():
    """A made-up paper, so the right answer to every follow-up is known."""
    text = ["They used BERT.", "BERT reached 94% accuracy.", "BERT reached 91% precision.",
            "SVM reached 81% accuracy."]
    return from_upload("checkpoint", title="Checkpoint example (synthetic)", abstract="",
                       sections=[("Results", text)], parser_version="checkpoint-v1",
                       source_bytes="\n".join(text).encode())


def answer_quality(gold, predictions) -> dict:
    """How the shown answers compare with the references. Being shown is not being correct."""
    shown = [p for p in predictions if p["status"] != "not_in_paper"]
    alone = [evaluate({pid: paper}, [p]) for p in shown for pid, paper in gold.items()
             if paper["qas"][0]["question_id"] == p["question_id"]]
    return {"questions": len(gold), "answers_shown": len(shown),
            "shown_exact_match": sum(m["Answer F1"] == 1 for m in alone),
            "shown_answer_f1": [round(m["Answer F1"], 3) for m in alone],
            "shown_evidence_f1": [round(m["Evidence F1"], 3) for m in alone],
            "all_questions": evaluate(gold, predictions)}


class Switch:
    """Lets a test break the model and repair it while the server keeps running."""

    def __init__(self, model):
        self.current = model

    def complete(self, instruction, data):
        return self.current.complete(instruction, data)


class Steps:
    def __init__(self):
        self.items: list[dict[str, Any]] = []

    def add(self, journey: str, step: str, result: bool | str, **detail) -> None:
        status = result if isinstance(result, str) else "pass" if result else "fail"
        self.items.append({"journey": journey, "step": step, "status": status, **detail})


def quotes_are_exact(record: Mapping, paper: Mapping) -> bool:
    """Checked here again, independently of the API's own validator."""
    text = {p["paragraph_id"]: " ".join(" ".join(p["sentences"]).split())
            for s in paper["sections"] for p in s["paragraphs"]}
    return all(" ".join(e["quote"].split()) in text.get(e["paragraph_id"], "")
               for e in record["evidence"])


def refused(record: Mapping) -> bool:
    return (record["status"] == "not_in_paper" and not record["evidence"]
            and bool(record["clarifications"]))


def run_checkpoint(rows, questions, *, encoder, model, broken, session_dir) -> dict:
    """`questions` is the regression set's list. `broken` maps an expected error code to a
    model that fails that way."""
    wanted = {q["paper_id"]: q["question_id"] for q in questions}
    papers = {str(r["id"]): r for r in rows if str(r["id"]) in wanted}
    if set(papers) != set(wanted):
        raise ValueError("The dataset does not contain every regression paper")
    example = conversation_paper()
    documents = [example, *(from_qasper(r) for r in papers.values())]
    switch, steps = Switch(model), Steps()

    @contextmanager
    def server():
        app = build_app(documents, workspace_id="checkpoint", encoder=encoder, model=switch,
                        settings=Settings("core", session_dir, 60, ""))
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client

    def start(api, doc_id):
        response = api.post("/api/sessions", json={"doc_id": doc_id})
        response.raise_for_status()
        return "/api/sessions/" + response.json()["session_id"]

    def ask(api, url, question):
        response = api.post(url + "/questions", json={"question": question})
        body = response.json()
        return (body, None) if response.status_code == 200 else (None, body["error"]["code"])

    with server() as api:
        # J1: select or upload a paper.
        listed = {p["doc_id"] for p in api.get("/api/papers").json()}
        shown = {d.doc_id: api.get("/api/papers/" + d.doc_id).json() for d in documents}
        steps.add("J1", "every paper is listed and opens with its sections",
                  listed == set(shown) and all(p.get("sections") for p in shown.values()),
                  papers=len(shown))
        steps.add("J1", "unknown paper gives 404", api.get("/api/papers/none").status_code == 404)
        uploads = any("post" in methods for path, methods in api.get("/openapi.json").json()
                      ["paths"].items() if path.startswith("/api/") and "session" not in path)
        # Detects the endpoint only. Add upload checks here once Part 2 has built it.
        steps.add("J1", "upload a PDF", "not_checked" if uploads else "not_built")

        # J2: answers with evidence on the fixed regression questions, scored by Part 3.
        codes, exact, predictions, gold, times = Counter(), True, [], {}, []
        for paper_id, qid in wanted.items():
            question, = (text for key, text, _ in iter_questions(papers[paper_id]) if key == qid)
            reference = to_official_paper(papers[paper_id])
            gold[paper_id] = {"qas": [q for q in reference["qas"] if q["question_id"] == qid]}
            url, began = start(api, paper_id), time.perf_counter()
            record, code = ask(api, url, question)
            times.append(round((time.perf_counter() - began) * 1000))
            codes[code or record["status"]] += 1
            if record:
                exact = exact and quotes_are_exact(record, shown[paper_id])
                predictions.append(from_answer_record(
                    dict(record, question_id=qid, latency_ms=times[-1]),
                    paragraph_lookup(papers[paper_id])))
        answered = codes["supported"] + codes["inferred"]
        steps.add("J2", "every regression question gets an answer, a refusal or a clear error",
                  set(codes) <= WITHHELD | {"supported", "inferred", "not_in_paper"},
                  outcomes=dict(codes))
        steps.add("J2", "at least one answer is shown, and every quote is exact text",
                  answered > 0 and exact, answered=answered)
        quality = answer_quality(gold, predictions)
        steps.add("J2", "every citation maps to a paragraph the evaluation knows",
                  quality["all_questions"]["Unknown citations dropped"] == 0)

        # J3: follow-ups in one session.
        talk = start(api, example.doc_id)
        first, code = ask(api, talk, METHOD)
        steps.add("J3", "first question", bool(first) and "BERT" in first["answer"], error=code)
        for question, expected in FOLLOW_UPS:
            record, code = ask(api, talk, question)
            steps.add("J3", f"follow-up: {question}",
                      bool(record) and expected in record["answer"]
                      and quotes_are_exact(record, shown[example.doc_id]), error=code)
        before = api.get(talk).json()

        # J4: questions the papers do not answer.
        outcomes = Counter()
        for paper_id, question in zip(sorted(wanted), MISLEADING):
            record, code = ask(api, start(api, paper_id), question)
            outcomes[code or ("refused" if refused(record) else "claim_shown")] += 1
        steps.add("J4", "no claim is shown for a misleading question",
                  set(outcomes) <= WITHHELD | {"refused"}, outcomes=dict(outcomes))

        # J5: the model breaks, then works again, in one session.
        url = start(api, example.doc_id)
        for expected, bad in broken.items():
            switch.current = bad
            _, code = ask(api, url, METHOD)
            steps.add("J5", f"{expected}: clear error and nothing saved",
                      code == expected and api.get(url).json()["turns"] == [], error=code)
        switch.current = model
        record, code = ask(api, url, METHOD)
        steps.add("J5", "the same session answers after the repair",
                  bool(record) and len(api.get(url).json()["turns"]) == 1, error=code)

    with server() as api:
        after = api.get(talk)
        steps.add("J3", "the session is unchanged after a server restart",
                  after.status_code == 200 and after.json() == before and bool(before["turns"]))

    failed = any(s["status"] == "fail" for s in steps.items)
    return {"execution": {"result": "fail" if failed else "pass",
                          "not_built": [f"{s['journey']} {s['step']}" for s in steps.items
                                        if s["status"] == "not_built"],
                          "steps": steps.items},
            "answer_quality": quality}
