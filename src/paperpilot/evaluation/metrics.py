"""Part 3 metrics: the official QASPER scores plus the extra metrics our plan requires.

Official (computed by the vendored evaluator, unchanged):
    Answer F1, Answer F1 by type, Evidence F1, missing predictions.
Extra (ours, documented here):
    evidence precision/recall, yes/no accuracy, unanswerable precision/recall,
    status counts, latency and token summaries.

Predictions are one record per question in the official shape::

    {"question_id": str, "predicted_answer": str, "predicted_evidence": [paragraph text, ...]}

optionally with "latency_ms", "tokens_in", "tokens_out" and "status". Use
``from_answer_record`` to convert the team's shared answer format into this shape.
"""
from __future__ import annotations

import statistics
from typing import Any, Iterable, Mapping

from paperpilot.evaluation import official_qasper_evaluator as official

UNANSWERABLE = "Unanswerable"


def from_answer_record(record: Mapping[str, Any], paragraphs: Mapping[str, str]) -> dict:
    """Convert a shared-format answer record (Team Guide §5) to an official prediction.

    ``paragraphs`` maps passage IDs to paragraph text (see ``gold.paragraph_lookup``).
    Unknown passage IDs are dropped and counted, so an invented citation can never
    earn evidence credit.
    """
    status = record.get("status")
    answer = UNANSWERABLE if status == "not_in_paper" else record.get("answer", "")
    evidence, unknown = [], 0
    for item in record.get("evidence") or []:
        text = paragraphs.get(item.get("paragraph_id", ""))
        if text is None:
            unknown += 1
        elif text not in evidence:
            evidence.append(text)
    pred = {
        "question_id": record["question_id"],
        "predicted_answer": answer,
        "predicted_evidence": [] if status == "not_in_paper" else evidence,
        "status": status,
        "unknown_citations": unknown,
    }
    for key in ("latency_ms", "tokens_in", "tokens_out"):
        if key in record:
            pred[key] = record[key]
    return pred


def _prf(pred: list, gold: list) -> tuple[float, float, float]:
    """Paragraph precision/recall/F1, consistent with official.paragraph_f1_score."""
    if not gold and not pred:
        return 1.0, 1.0, 1.0
    same = len(set(gold) & set(pred))
    if same == 0:
        return 0.0, 0.0, 0.0
    p, r = same / len(pred), same / len(gold)
    return p, r, 2 * p * r / (p + r)


def _is_unanswerable(answer: str) -> bool:
    return official.normalize_answer(answer) == "unanswerable"


def _summary(values: list[float]) -> dict | None:
    if not values:
        return None
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]
    return {"n": len(values), "mean": statistics.fmean(values),
            "p50": statistics.median(values), "p95": p95}


def evaluate(gold_papers: Mapping[str, Any], predictions: Iterable[Mapping[str, Any]],
             text_evidence_only: bool = False) -> dict:
    """Score predictions against gold papers in the official JSON shape.

    ``gold_papers`` comes from ``gold.to_official_gold``. Only questions present in
    ``gold_papers`` are scored; predictions for other questions are ignored.
    """
    gold = official.get_answers_and_evidence(gold_papers, text_evidence_only)
    preds = {p["question_id"]: p for p in predictions}

    # 1) Official numbers, computed by the unmodified evaluator.
    result = official.evaluate(
        gold, {qid: {"answer": p["predicted_answer"], "evidence": p["predicted_evidence"]}
               for qid, p in preds.items()})

    # 2) Extra metrics.
    ev_p, ev_r = [], []
    yn_total = yn_correct = 0
    ua_tp = ua_fp = ua_fn = 0
    unknown_citations = 0
    status_counts: dict[str, int] = {}

    for qid, refs in gold.items():
        pred = preds.get(qid)
        answer = pred["predicted_answer"] if pred else ""
        evidence = pred["predicted_evidence"] if pred else []

        # Evidence P/R taken from the reference with the best F1 (same choice as official).
        # A missing prediction scores 0, exactly as in the official evaluator.
        best = (0.0, 0.0, 0.0) if pred is None else max(
            (_prf(evidence, ref["evidence"]) for ref in refs), key=lambda x: x[2])
        ev_p.append(best[0])
        ev_r.append(best[1])

        # Yes/no accuracy over questions with at least one boolean reference.
        bool_refs = {ref["answer"].lower() for ref in refs if ref["type"] == "boolean"}
        if bool_refs:
            yn_total += 1
            yn_correct += official.normalize_answer(answer) in bool_refs

        # Unanswerable detection: gold = every annotator marked it unanswerable.
        gold_ua = all(ref["type"] == "none" for ref in refs)
        pred_ua = pred is not None and _is_unanswerable(answer)
        ua_tp += gold_ua and pred_ua
        ua_fp += (not gold_ua) and pred_ua
        ua_fn += gold_ua and not pred_ua

        if pred:
            unknown_citations += pred.get("unknown_citations", 0)
            status = pred.get("status") or "unknown"
            status_counts[status] = status_counts.get(status, 0) + 1

    def ratio(a, b):
        return a / b if b else None

    scored = [p for qid, p in preds.items() if qid in gold]
    result.update({
        "Questions": len(gold),
        "Evidence precision": statistics.fmean(ev_p) if ev_p else 0.0,
        "Evidence recall": statistics.fmean(ev_r) if ev_r else 0.0,
        "Yes/no accuracy": ratio(yn_correct, yn_total),
        "Yes/no questions": yn_total,
        "Unanswerable precision": ratio(ua_tp, ua_tp + ua_fp),
        "Unanswerable recall": ratio(ua_tp, ua_tp + ua_fn),
        "Unknown citations dropped": unknown_citations,
        "Status counts": status_counts,
        "Latency ms": _summary([p["latency_ms"] for p in scored if "latency_ms" in p]),
        "Tokens in": _summary([p["tokens_in"] for p in scored if "tokens_in" in p]),
        "Tokens out": _summary([p["tokens_out"] for p in scored if "tokens_out" in p]),
    })
    return result
