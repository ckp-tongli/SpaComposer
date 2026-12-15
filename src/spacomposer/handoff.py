"""Bind a selected Thinker candidate to an executable WorkOrder."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from .contracts import ScientificPlan, WorkOrder, normalize_work_fields
from .skills import load_skills
from .validator import ContractValidator


def execution_validator() -> ContractValidator:
    return ContractValidator(skill_ids=load_skills())


def bind_plan(
    payload: Mapping[str, Any],
    *,
    candidate_id: str | None = None,
    bindings: Mapping[str, Any] | None = None,
    request: str = "",
) -> ScientificPlan:
    """Read a typed plan or bind one Judge-selected candidate from a CLI result."""
    if not isinstance(payload, Mapping):
        raise ValueError("Plan JSON must be an object")
    if payload.get("success") is False:
        raise ValueError("Thinker did not complete the supplied plan")
    output = payload.get("output", payload)
    if isinstance(output, Mapping) and "work_orders" in output:
        if candidate_id or bindings is not None:
            raise ValueError("A ScientificPlan already contains its execution bindings")
        plan = ScientificPlan.from_dict(output)
        execution_validator().validate_plan(plan).raise_for_errors()
        return plan

    if not candidate_id or not isinstance(bindings, Mapping):
        raise ValueError("A Thinker result requires --candidate and --bindings")
    bindings = normalize_work_fields(bindings)
    metadata = payload.get("metadata", {})
    selected = metadata.get("judge_result", {}).get("selected_candidates", ())
    if not any(item.get("candidate_id") == candidate_id for item in selected):
        raise ValueError(f"{candidate_id!r} was not selected by the Thinker Judge")
    candidates = [
        candidate
        for branch in metadata.get("branches", {}).values()
        for candidate in branch.get("candidates", ())
        if candidate.get("candidate_id") == candidate_id
    ]
    if len(candidates) != 1:
        raise ValueError(f"Expected one saved candidate for {candidate_id!r}")
    candidate = candidates[0]
    objective = str(bindings.get("objective", "")).strip()
    if not objective:
        raise ValueError("Set objective in the bindings to describe the concrete analysis to run")
    declared = {
        "objective", "input_artifacts", "skill_ids",
        "fixed_parameters", "acceptance_checks", "expected_outputs", "boundaries", "budget",
    }
    unknown = bindings.keys() - declared
    if unknown:
        raise ValueError(f"Unknown execution bindings: {sorted(unknown)}")
    context = {
        "candidate_id": candidate_id,
        "analysis": candidate.get("analysis"),
        "purpose": candidate.get("purpose"),
        "units": candidate.get("units", []),
        "plan_text": candidate.get("plan_text"),
        "limitations": candidate.get("limitations"),
        "shared_preparation": metadata.get("shared_preparation"),
    }
    identity = json.dumps([context, bindings, request], sort_keys=True, ensure_ascii=False)
    run_id = "act-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    order = WorkOrder.from_dict({
        **bindings,
        "objective": objective,
        "run_id": run_id,
        "order_id": candidate_id,
        "task_kind": "analysis",
        "method_card_ids": [],
    })
    plan = ScientificPlan(
        run_id=run_id,
        user_request=request.strip() or objective,
        work_orders=(order,),
        rationale=json.dumps(context, ensure_ascii=False, indent=2),
    )
    execution_validator().validate_plan(plan).raise_for_errors()
    return plan


def resolve_files(plan: ScientificPlan, base: Path) -> ScientificPlan:
    """Resolve data bindings relative to the file that declares them."""
    from dataclasses import replace

    orders = []
    for order in plan.work_orders:
        artifacts = []
        for artifact in order.input_artifacts:
            uri = Path(artifact.uri).expanduser()
            path = (base / uri).resolve(strict=True)
            if artifact.kind == "file" and not path.is_file():
                raise ValueError(f"Data artifact {artifact.artifact_id!r} is not a file")
            artifacts.append(replace(artifact, uri=str(path)))
        orders.append(replace(order, input_artifacts=tuple(artifacts)))
    return replace(plan, work_orders=tuple(orders))
