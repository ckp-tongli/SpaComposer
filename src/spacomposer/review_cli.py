"""Command-line entry point for post-execution scientific review."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import replace
from pathlib import Path
import sys

from .contracts import ScientificPlan
from .llm import OpenAIModel
from .result_review import CycleController, CycleState, ReviewResult, review_execution


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Review an OpenHands execution result and create a traceable scientific report."
    )
    parser.add_argument("--plan", required=True, type=Path, help="ScientificPlan JSON file.")
    parser.add_argument("--execution", required=True, type=Path, help="OpenHands act_result.json file.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for result report and cycle state.")
    parser.add_argument("--model", default=None, help="Optional reviewer model. Defaults to WORKER_MODEL or THINKER_MODEL.")
    parser.add_argument("--decision", choices=("pending", "stop", "continue", "repair"), default="pending")
    parser.add_argument("--feedback", default="", help="User feedback to carry into the next planning cycle.")
    parser.add_argument("--interactive", action="store_true", help="Read the report and choose a question, continue, repair or stop.")
    parser.add_argument("--request-file", type=Path, help="Original background and question for a historical handoff.")
    parser.add_argument("--data-profile", type=Path, help="Supplementary data description JSON.")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--deterministic-only", action="store_true", help="Skip the LLM reviewer and use contract evidence only.")
    return parser


def choose_follow_up(review: ReviewResult) -> tuple[str, str]:
    while True:
        try:
            choice = input("[S] Stop   [C] New question   [R] Repair   [number] Select question > ").strip().lower()
            if choice in {"s", "stop"}:
                return "stop", ""
            if choice in {"c", "continue", "r", "repair"}:
                feedback = input("Research question or repair instructions > ").strip()
                if choice in {"r", "repair"}:
                    return "repair", feedback
                if feedback:
                    return "continue", feedback
            if choice.isdecimal() and 1 <= int(choice) <= len(review.unresolved_questions):
                return "continue", review.unresolved_questions[int(choice) - 1]
            print("Choose a listed number or enter S, C or R.")
        except (EOFError, KeyboardInterrupt):
            return "pending", ""


def review_run(
    plan: ScientificPlan, execution: dict, directory: Path, *,
    model_name: str | None = None, interactive: bool = False, decision: str = "pending",
    feedback: str = "", timeout: float = 180.0,
) -> tuple[ReviewResult, CycleState]:
    model = None
    if model_name:
        prefix = "OPENAI" if os.environ.get("OPENAI_API_KEY") else "LLM"
        key = os.environ.get(f"{prefix}_API_KEY")
        url = os.environ.get(f"{prefix}_BASE_URL")
        if key:
            model = OpenAIModel(model_name.removeprefix("openai/"), api_key=key, base_url=url, max_retries=0)
        else:
            print("Reviewer API key unavailable. Saving the execution evidence only.", file=sys.stderr)
    run, review, report, state = review_execution(
        plan, execution, model=model, output_directory=directory, timeout_seconds=timeout,
        decision="pending" if interactive else decision, user_feedback=feedback,
    )
    assert state is not None
    if interactive:
        print(report)
        decision, feedback = choose_follow_up(review)
        if decision != "pending":
            state = CycleController(directory).save(
                run, review, directory / "result_report.md", decision=decision, user_feedback=feedback,
            )
    return review, state


def plan_follow_up(context_path: Path, directory: Path, model_name: str) -> int:
    from .cli import main as plan_main
    from .report_cli import _replace_text

    directory.mkdir(parents=True)
    status = plan_main([
        "--cycle-context", str(context_path), "--composer", "adaptive", "--model", model_name.removeprefix("openai/"),
        "--output", str(directory / "composer_result.json"),
        "--compile-output", str(directory / "scientific_plan.json"), "--quiet",
    ])
    if status == 0:
        payload = json.loads((directory / "composer_result.json").read_text(encoding="utf-8"))
        (directory / "plan.md").write_text(payload["metadata"]["report_text"], encoding="utf-8")
        state_path = context_path.with_name("cycle_state.json")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state.update(status="next_plan_created", next_plan=str((directory / "scientific_plan.json").resolve()))
        _replace_text(state_path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    return status


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        plan = ScientificPlan.from_dict(json.loads(args.plan.read_text(encoding="utf-8-sig")))
        context = dict(plan.research_context)
        if args.request_file:
            context["original_request"] = args.request_file.read_text(encoding="utf-8-sig")
        if args.data_profile:
            context["data_profile"] = json.loads(args.data_profile.read_text(encoding="utf-8-sig"))
        plan = replace(plan, research_context=context)
        execution = json.loads(args.execution.read_text(encoding="utf-8-sig"))
        model_name = args.model or os.environ.get("WORKER_MODEL") or os.environ.get("THINKER_MODEL")
        review, state = review_run(
            plan, execution, args.output_dir, model_name=None if args.deterministic_only else model_name,
            interactive=args.interactive, decision=args.decision, feedback=args.feedback, timeout=args.timeout,
        )
        print(json.dumps({
            "run_id": plan.run_id,
            "status": review.status,
            "recommended_action": review.recommended_action,
            "reviewer_status": review.reviewer_status,
            "output_directory": str(args.output_dir.resolve()),
            "cycle_state": state.to_dict() if state else None,
        }, ensure_ascii=False, indent=2))
        if (args.interactive and state.status == "awaiting_next_plan" and model_name
                and not args.deterministic_only and (os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY"))):
            return plan_follow_up(args.output_dir / "next_cycle_context.json",
                                  args.output_dir / "next_plan", model_name)
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(f"Result review failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
