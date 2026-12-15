"""Command-line entry point for executing a selected plan with OpenHands."""

from __future__ import annotations

import argparse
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
        plan = resolve_files(plan, (args.bindings or args.plan).resolve().parent)
        adapter = OpenHandsAdapter(args.output_dir, args.analysis_python, args.model)
        args.output_dir.mkdir(parents=True)
        (args.output_dir / "handoff.json").write_text(
            json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        result = adapter.execute(plan)
        result_path = args.output_dir / "act_result.json"
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(result_path.resolve())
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
