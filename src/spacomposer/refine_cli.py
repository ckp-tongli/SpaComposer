"""Command-line entry point for the independent ReFine mode."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .contracts import ExecutionBudget
from .llm import OpenAIModel
from .refine import RefineAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Refine a free-form scientific research seed into an analysis plan."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--seed", help="Natural-language research seed.")
    source.add_argument("--seed-file", type=Path, help="UTF-8 file containing a research seed.")
    parser.add_argument("--context", default="", help="Optional prose context or pasted plan.")
    parser.add_argument("--context-file", type=Path, help="Optional UTF-8 context file.")
    parser.add_argument("--data-notes", default="", help="Optional prose description of available data.")
    parser.add_argument("--data-file", type=Path, help="Optional UTF-8 data-notes file.")
    parser.add_argument("--focus", default="", help="Optional refinement focus, e.g. mechanism or validation.")
    parser.add_argument("--constraints", default="", help="Optional prose constraints.")
    parser.add_argument("--model", default=None, help="Model name; defaults to WORKER_MODEL or THINKER_MODEL.")
    parser.add_argument("--output", type=Path, help="Optional JSON output path.")
    parser.add_argument("--timeout", type=float, default=1000.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    seed = args.seed if args.seed is not None else args.seed_file.read_text(encoding="utf-8")
    context = args.context
    if args.context_file:
        context = "\n\n".join(part for part in [context, args.context_file.read_text(encoding="utf-8")] if part)
    data_notes = args.data_notes
    if args.data_file:
        data_notes = "\n\n".join(part for part in [data_notes, args.data_file.read_text(encoding="utf-8")] if part)
    model_name = args.model or os.environ.get("WORKER_MODEL") or os.environ.get("THINKER_MODEL")
    if not model_name:
        raise SystemExit("Set --model, WORKER_MODEL, or THINKER_MODEL.")
    agent = RefineAgent(
        OpenAIModel(model_name),
        timeout_seconds=args.timeout,
    )
    result = agent.run(
        seed,
        context=context,
        data_notes=data_notes,
        focus=args.focus,
        constraints=args.constraints,
    )
    rendered = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())

