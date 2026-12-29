"""Run journeys J1-J5 through the app, the AI core and the evaluation. Development data only.

    HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/integration_checkpoint.py
    LLM_MODEL=... LLM_PORT=... python scripts/integration_checkpoint.py --local-llm \
        --model-version "<weights, quantization, server build, context size>"

Exits with 1 if a step fails. That covers execution only: answer quality is reported separately. See docs/integration-checkpoint.md.
"""

import argparse
import json
import os
import socket
import tempfile
from pathlib import Path

import httpx

from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.dataset import load_qasper
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.evaluation.baselines import PROMPT_VERSION
from paperpilot.evaluation.checkpoint import run_checkpoint
from paperpilot.evaluation.regression import verify

ROOT = Path(__file__).resolve().parents[1]


def closed_port():
    """A port nothing listens on, like a model server that is not running."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def load_development_rows(regression):
    """Verify the set first, so a held-out or unknown split never reaches the loader."""
    verify(regression)
    return load_qasper(regression["source_split"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-llm", action="store_true")
    parser.add_argument("--model-version", help="Required with --local-llm")
    parser.add_argument("--out", type=Path, help="Also write the report here")
    args = parser.parse_args()
    if args.local_llm and not args.model_version:
        parser.error("--local-llm needs --model-version, so the run can be reproduced")
    regression = json.loads((ROOT / "eval" / "regression_set.json").read_text(encoding="utf-8"))
    rows = load_development_rows(regression)
    model = LocalChat.from_env() if args.local_llm else SentenceBaseline()
    broken = {
        "backend_unavailable": LocalChat("broken", port=closed_port(), timeout=5),
        # The local server accepts any key, so its rejection is simulated.
        "auth_failed": LocalChat("broken", api_key="wrong", transport=httpx.MockTransport(
            lambda request: httpx.Response(401))),
    }
    with tempfile.TemporaryDirectory() as sessions:
        report = run_checkpoint(rows, regression["questions"], encoder=load_encoder(),
                                model=model, broken=broken, session_dir=Path(sessions))
    report = {"split": regression["source_split"], "regression_sha256": regression["sha256"],
              "dataset_fingerprint": rows._fingerprint, "provider": type(model).__name__,
              **({"model": model.model, "model_version": args.model_version,
                  "prompt_version": PROMPT_VERSION} if args.local_llm else {}), **report}
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    raise SystemExit(report["execution"]["result"] != "pass")


if __name__ == "__main__":
    main()
