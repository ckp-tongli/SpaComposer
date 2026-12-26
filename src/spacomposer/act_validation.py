"""Verify files and simple data contracts produced by an Act attempt."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .contracts import ArtifactRef, WorkOrder


def output_path(directory: Path, name: str) -> Path:
    path = Path(name)
    if not name or path.is_absolute() or path.drive or ".." in path.parts:
        raise ValueError(f"Expected an output path relative to the analysis directory: {name!r}")
    resolved = (directory / path).resolve()
    if resolved == directory.resolve() or not resolved.is_relative_to(directory.resolve()):
        raise ValueError(f"Output path escapes the analysis directory: {name!r}")
    return resolved


def validate_outputs(
    order: WorkOrder, directory: Path | None,
) -> tuple[tuple[ArtifactRef, ...], dict[str, Any], list[str]]:
    artifacts = []
    checks: dict[str, Any] = {}
    errors = []
    outputs: dict[str, Path] = {}
    for output in order.expected_outputs:
        try:
            if directory is None:
                raise ValueError("No analysis was run")
            path = output_path(directory, output.path)
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Missing or empty file {output.path}")
            if output.path == "findings.md" and not path.read_text(encoding="utf-8-sig").strip():
                raise ValueError("Empty findings.md")
            outputs[output.output_id] = path
            artifacts.append(ArtifactRef(output.output_id, str(path), output.kind, path.suffix.lstrip("."), "output"))
        except (OSError, ValueError) as exc:
            if output.required:
                errors.append(f"{output.output_id}: {exc}")
    for check in order.acceptance_checks:
        try:
            path = outputs.get(check.target)
            if path is None:
                raise ValueError(f"Output {check.target!r} is unavailable")
            if check.kind == "file_exists":
                detail = "File exists and is nonempty"
            elif check.kind == "csv_columns":
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream)
                    missing = set(check.parameters["columns"]) - set(reader.fieldnames or [])
                    if missing or next(reader, None) is None:
                        raise ValueError(f"Missing columns or no data rows: {sorted(missing)}")
                detail = "CSV has the required columns and data rows"
            elif check.kind == "json_equals":
                document = json.loads(path.read_text(encoding="utf-8"))
                mismatched = [
                    name for name, expected in check.parameters["values"].items()
                    if name not in document or document[name] != expected
                ]
                if mismatched:
                    raise ValueError(f"Unexpected value for {', '.join(mismatched)}")
                detail = "JSON values match the contract"
            else:
                raise ValueError(f"No programmatic validation for {check.kind!r}")
            checks[check.check_id] = {"passed": True, "detail": detail}
        except (KeyError, OSError, ValueError, TypeError, AttributeError, csv.Error) as exc:
            checks[check.check_id] = {"passed": False, "detail": str(exc)}
            if check.required:
                errors.append(f"{check.check_id}: {exc}")
    return tuple(artifacts), checks, errors
