"""Gold evidence coverage of the hybrid prompt for the 129 validation yes/no questions. Offline.

A gold string counts only if it equals a whole paper paragraph after collapsing whitespace.
"In prompt" means at least one such paragraph contributed a sentence to the prompt.
The last line splits all 129 questions by annotation kind (the PR #28 rule) and gold label;
"mixed" means the annotators disagree.

    HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/yesno_diagnosis/evidence_coverage.py
"""
from collections import Counter
from paperpilot.core import yesno_experiment as e
from paperpilot.core.dataset import load_qasper
from paperpilot.core.documents import from_qasper
from paperpilot.core.evidence_failure_analysis import coverage
from paperpilot.core.generation import _context
from paperpilot.core.retrieval import Scope
from paperpilot.core.retrieval.hybrid import Hybrid
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.evaluation.gold import to_official_paper
rows=load_qasper("validation"); enc=load_encoder(offline=True); frozen=set(e.select(rows))
def norm(s): return " ".join(s.split())
res=[]
for row in rows:
    qs=[]
    for q in to_official_paper(row)["qas"]:
        refs=[a["answer"] for a in q["answers"]]
        if any(r.get("yes_no") is not None for r in refs): qs.append((q,refs))
    if not qs: continue
    doc=from_qasper(row); sc=Scope("cov",doc.doc_id,doc.document_version); ix=Hybrid(doc,scope=sc,encoder=enc)
    look=doc.paragraph_lookup()
    for q,refs in qs:
        spans,_=_context(doc,ix,sc,q["question"])
        got={norm(look[l.source_id]) for l in spans.values() if l.source_id in look}
        paras={norm(p) for p in look.values()}
        ev=[{norm(x) for x in r["evidence"]}&paras for r in refs if r.get("yes_no") is not None]
        res.append(dict(id=q["question_id"],frozen=q["question_id"] in frozen,
          label=[r.get("yes_no") for r in refs],gold=any(ev),any=any(s&got for s in ev),
          full=any(s and s<=got for s in ev),ctx=len(spans),
          kind=coverage(doc,refs,spans)[0]))
for name,g in (("all",res),("frozen",[r for r in res if r["frozen"]]),
  ("frozen yes",[r for r in res if r["frozen"] and r["label"][0]]),("frozen no",[r for r in res if r["frozen"] and not r["label"][0]])):
    print(name,"n",len(g),"has paragraph gold",sum(r["gold"] for r in g),"any gold in prompt",sum(r["any"] for r in g),"one annotator's full evidence",sum(r["full"] for r in g),"empty ctx",sum(r["ctx"]==0 for r in g))
def gold(labels):
    seen={x for x in labels if x is not None}
    return "mixed" if len(seen)>1 else "yes" if True in seen else "no"
print("annotation kind",{f"{k} {g}":n for (k,g),n in sorted(Counter((r["kind"],gold(r["label"])) for r in res).items())})
