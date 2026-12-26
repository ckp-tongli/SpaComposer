"""Render an existing plan result as a clean Markdown report."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from .graphical_abstract import add_abstract, render_svg, summarize_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract the Markdown report from an existing SpaComposer JSON result."
    )
    parser.add_argument("--input", required=True, type=Path, help="Plan result JSON file.")
    parser.add_argument("--output", type=Path, help="Markdown output path. Defaults to input path with .md suffix.")
    parser.add_argument("--graphical-abstract", action="store_true", help="Add an SVG with one model call.")
    parser.add_argument("--model", help="Model for the graphical abstract. Defaults to THINKER_MODEL or WORKER_MODEL.")
    return parser


def _find_report(payload: Any) -> str:
    """Find the final report without selecting intermediate stage text."""
    if isinstance(payload, dict):
        direct = payload.get("report_text")
        if isinstance(direct, str) and direct.strip():
            return direct.strip()
        output = payload.get("output")
        if isinstance(output, dict):
            response = output.get("response")
            if isinstance(response, str) and response.strip():
                return response.strip()
        response = payload.get("response")
        if isinstance(response, str) and response.strip():
            return response.strip()
    raise ValueError("The JSON result does not contain a completed Markdown report.")


def _replace_text(path: Path, text: str) -> None:
    """Keep the existing file readable until its replacement is ready."""
    with NamedTemporaryFile(delete=False, dir=path.parent) as handle:
        temp_path = Path(handle.name)
    try:
        temp_path.write_text(text, encoding="utf-8")
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def export_markdown(report: str, output: Path, *, abstract_model: str | None = None) -> bool:
    """Save the full report before attempting its optional graphical abstract."""
    markdown = report.rstrip() + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(markdown, encoding="utf-8")
    if abstract_model is None:
        return True

    from openai import OpenAIError

    svg_path = output.with_suffix(".abstract.svg")
    try:
        spec = summarize_report(markdown, abstract_model)
        svg = render_svg(spec)
        illustrated_report = add_abstract(markdown, spec, svg_path.name)
        _replace_text(svg_path, svg)
        _replace_text(output, illustrated_report)
    except OpenAIError as exc:
        status = getattr(exc, "status_code", None)
        reason = f"HTTP {status}" if status is not None else type(exc).__name__
        print(f"Graphical abstract failed ({reason}). The Markdown report is at {output}.", file=sys.stderr)
        return False
    except (ValueError, OSError) as exc:
        print(f"Graphical abstract failed: {exc}. The Markdown report is at {output}.", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    payload = json.loads(args.input.read_text(encoding="utf-8-sig"))
    if isinstance(payload, dict) and payload.get("success") is False:
        parser.error("The saved plan is incomplete. Check its termination_detail before exporting a report.")
    report = _find_report(payload)
    output = args.output or args.input.with_suffix(".md")
    model_name = None
    if args.graphical_abstract:
        if output.suffix.lower() != ".md":
            parser.error("--graphical-abstract requires a .md output path.")
        if args.input.resolve() == output.with_suffix(".abstract.svg").resolve():
            parser.error("The SVG output must use a path separate from the input.")
        metadata = payload.get("metadata") or {}
        if metadata.get("report_status") not in (None, "completed"):
            parser.error("--graphical-abstract requires a completed plan.report.")
        model_name = args.model or os.environ.get("THINKER_MODEL") or os.environ.get("WORKER_MODEL")
        if not model_name:
            parser.error("Set --model, THINKER_MODEL, or WORKER_MODEL for the graphical abstract.")
    if args.input.resolve() == output.resolve():
        parser.error("The Markdown output must use a path separate from the input.")
    exported = export_markdown(report, output, abstract_model=model_name)
    print(output)
    return 0 if exported else 1


if __name__ == "__main__":
    sys.exit(main())
