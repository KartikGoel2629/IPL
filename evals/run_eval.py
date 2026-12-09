"""Offline eval: same run_pipeline as the API, then DeepEval and optional MLflow GenAI.

Example:
    python -m evals.run_eval --split dev --repair-attempts 0
    python -m evals.run_eval --split dev --repair-attempts 1 --mlflow
"""

from __future__ import annotations

import os

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

import argparse
import json
from pathlib import Path

from nl2sql.config import AppSettings

from evals.deepeval_metrics import score_with_deepeval
from evals.harness import evaluate_gold, load_gold, summarize


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the IPL gold set through run_pipeline.")
    parser.add_argument("--split", choices=("dev", "test", "all"), default="dev")
    parser.add_argument("--repair-attempts", type=int, default=1)
    parser.add_argument("--mlflow", action="store_true", help="Log the run with MLflow GenAI.")
    parser.add_argument("--templates", action="store_true", help="Use L2 template SQL instead of Sarvam.")
    args = parser.parse_args()

    overrides: dict[str, object] = {"sql_max_repair_attempts": args.repair_attempts}
    if args.templates:
        overrides["sql_use_templates"] = True
    settings = AppSettings(**overrides)

    questions = load_gold(split=args.split)
    records = evaluate_gold(questions, settings=settings)
    metrics = summarize(records)
    metrics.update(score_with_deepeval(records))

    out_dir = Path("evals") / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (out_dir / "per_question.jsonl").write_text(
        "\n".join(json.dumps(row, default=str) for row in records) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(metrics, indent=2))

    if args.mlflow:
        from evals.mlflow_eval import log_genai_run

        run_id = log_genai_run(
            records,
            metrics,
            settings=settings,
            repair_attempts=args.repair_attempts,
        )
        print(f"mlflow_run_id={run_id}")


if __name__ == "__main__":
    main()
