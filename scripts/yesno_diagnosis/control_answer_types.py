"""Count Yes / No / Unanswerable / text predictions per gold type in the two control runs. Offline.

    HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/yesno_diagnosis/control_answer_types.py
"""
import json,collections
from paperpilot.core.dataset import load_qasper
from paperpilot.evaluation.gold import to_official_paper
P="results/raw/pr26-yesno/control_"
L=lambda f:[json.loads(l) for l in open(f,encoding="utf-8")]
out={}
for a in "AB":
    d={x["question_id"]:x["predicted_answer"] for x in L(P+a+".jsonl")}
    d.update({x["question_id"]:"ERR:"+x["error"] for x in L(P+a+".failures.jsonl")}); out[a]=d
kind={}
for r in load_qasper("train"):
    for q in to_official_paper(r)["qas"]:
        if q["question_id"] in out["A"]:
            refs=[x["answer"] for x in q["answers"]]
            b=[x["yes_no"] for x in refs if x.get("yes_no") is not None]
            kind[q["question_id"]]=("yes" if b[0] else "no") if b else "unans" if all(x["unanswerable"] for x in refs) else "other"
def c(v): return v if v.startswith("ERR") or v in("Yes","No","Unanswerable") else "text"
for k in("yes","no","unans","other"):
    for a in "AB": print(k,a,dict(collections.Counter(c(v) for q,v in out[a].items() if kind[q]==k)))
