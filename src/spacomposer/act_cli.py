"""Command-line entry point for executing a selected plan with OpenHands."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import sys

from .handoff import bind_plan, resolve_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a SpaComposer plan using OpenHands.")
    parser.add_argument("--plan", required=True, type=Path, help="Thinker result JSON or ScientificPlan JSON")
    parser.add_argument("--candidate", help="Judge-selected candidate ID from a Thinker result")
    parser.add_argument("--bindings", type=Path, help="JSON execution bindings for a selected candidate")
    parser.add_argument("--request-file", type=Path, help="Original research question for the handoff record")
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory for this Act run")
    parser.add_argument("--analysis-python", required=True, type=Path, help="Interpreter with the scientific libraries")
    parser.add_argument("--model", default=os.environ.get("WORKER_MODEL"), help="OpenHands model, default WORKER_MODEL")
    parser.add_argument("--review", action="store_true", help="Generate a biological report after execution.")
    parser.add_argument("--review-model", help="Model for interpretation and follow-up planning.")
    parser.add_argument("--interactive", action="store_true", help="Review results and run further cycles on user selection.")
    parser.add_argument("--cycles-dir", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not args.model:
        parser.error("Set --model or WORKER_MODEL.")
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from .work import OpenHandsAdapter

    try:
        payload = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        bindings = json.loads(args.bindings.read_text(encoding="utf-8-sig")) if args.bindings else None
        request = args.request_file.read_text(encoding="utf-8-sig") if args.request_file else ""
        plan = bind_plan(payload, candidate_id=args.candidate, bindings=bindings, request=request)
        source = args.bindings if isinstance(bindings, dict) and bindings.get("input_artifacts") else args.plan
        plan = resolve_files(plan, source.resolve().parent)
        if request:
            plan = replace(plan, research_context={**plan.research_context, "original_request": request})
        directory = args.output_dir
        cycle = 1
        while True:
            adapter = OpenHandsAdapter(directory, args.analysis_python, args.model)
            directory.mkdir(parents=True)
            (directory / "handoff.json").write_text(
                json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            result = adapter.execute(plan)
            result_path = directory / "act_result.json"
            result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(result_path.resolve())
            if not (args.review or args.interactive):
                break

            from .review_cli import plan_follow_up, review_run

            review_dir = directory / "review"
            review_model = args.review_model or os.environ.get("THINKER_MODEL") or args.model
            review, state = review_run(
                plan, result, review_dir, model_name=review_model, interactive=args.interactive,
            )
            print(f"{review.reviewer_status} · {state.result_report}")
            if state.status != "awaiting_next_plan":
                break
            cycle += 1
            next_dir = (args.cycles_dir or args.output_dir) / f"cycle-{cycle:03d}"
            if plan_follow_up(review_dir / "next_cycle_context.json", next_dir, review_model.removeprefix("openai/")):
                return 1
            payload = json.loads((next_dir / "scientific_plan.json").read_text(encoding="utf-8"))
            plan = resolve_files(bind_plan(payload), next_dir)
            directory = next_dir / "act"
        return 0 if result["success"] else 1
    except ModuleNotFoundError as exc:
        if exc.name == "openhands":
            print("Install SpaComposer with the act extra in a Python 3.12 environment.", file=sys.stderr)
            return 2
        raise
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Act setup failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
