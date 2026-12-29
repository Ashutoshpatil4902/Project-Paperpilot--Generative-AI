"""Run evaluate_generation.py with prompt A or B from PR #26 swapped in. Needs the Qwen3-4B server.

    PYTHONPATH=src python scripts/yesno_diagnosis/control.py A --local-llm --split train --limit 300 \
        --model-version "<model_version in results/yesno-diagnosis/control_A.json>" \
        --predictions results/raw/pr26-yesno/control_A.jsonl --out results/raw/pr26-yesno/control_A.json
"""
import sys
sys.path.insert(0,"scripts")
from paperpilot.core import generation, yesno_experiment as e
arm=sys.argv.pop(1)
generation.GENERATE=e.PROMPTS[arm]
import evaluate_generation
evaluate_generation.main()
