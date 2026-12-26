"""Versioned data contracts shared by orchestration-level agents.

These objects intentionally contain data only. Thinkers, worker adapters and
coordinators can therefore be replaced independently as long as they exchange
the same JSON-serializable contracts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping


SCHEMA_VERSION = "1.0"


def _tuple_of_strings(values: object) -> tuple[str, ...]:
    if values is None:
        return ()
    if isinstance(values, str):
        return (values,)
    return tuple(str(value) for value in values)


def normalize_work_fields(data: Mapping[str, Any]) -> dict[str, Any]:
    """Accept historical toolset metadata when it carries no tool restriction."""
    values = dict(data)
    values.pop("toolset_ids", None)
    if _tuple_of_strings(values.pop("allowed_tools", None)):
        raise ValueError("Legacy allowed_tools is nonempty. Review the task's execution restrictions before migrating it.")
    return values


@dataclass(frozen=True)
class ArtifactRef:
    """A logical input or output artifact without imposing a storage backend."""

    artifact_id: str
    uri: str
    kind: str = "file"
    format: str = ""
    role: str = "input"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ArtifactRef":
        return cls(**dict(data))


@dataclass(frozen=True)
class AcceptanceCheck:
    """A post-execution assertion evaluated by a WorkerAdapter or Critic."""

    check_id: str
    description: str
    kind: str = "reported"
    target: str = ""
    parameters: Mapping[str, Any] = field(default_factory=dict)
    required: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AcceptanceCheck":
        return cls(**dict(data))


@dataclass(frozen=True)
class ExpectedOutput:
    """An artifact or evidence item expected from one WorkOrder."""

    output_id: str
    kind: str
    description: str
    path: str = ""
    required: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ExpectedOutput":
        return cls(**dict(data))


FINDINGS_OUTPUT = ExpectedOutput(
    "findings", "markdown", "Concise findings derived from this script's computed results", "findings.md",
)


@dataclass(frozen=True)
class ExecutionBudget:
    """Bounded resources for one WorkOrder; None delegates to Worker defaults."""

    max_steps: int | None = None
    timeout_seconds: float | None = None
    max_retries: int = 0

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "ExecutionBudget":
        return cls(**dict(data or {}))


@dataclass(frozen=True)
class WorkOrder:
    """A typed scientific task sent from a Thinker to an execution adapter.

    ``method_card_ids`` remains in schema 1.0 for compatibility and may be empty.
    """

    run_id: str
    order_id: str
    objective: str
    task_kind: str
    input_artifacts: tuple[ArtifactRef, ...]
    method_card_ids: tuple[str, ...]
    skill_ids: tuple[str, ...] = ()
    hypothesis: str = ""
    dependencies: tuple[str, ...] = ()
    fixed_parameters: Mapping[str, Any] = field(default_factory=dict)
    acceptance_checks: tuple[AcceptanceCheck, ...] = ()
    expected_outputs: tuple[ExpectedOutput, ...] = ()
    boundaries: tuple[str, ...] = ()
    budget: ExecutionBudget = field(default_factory=ExecutionBudget)
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "WorkOrder":
        values = normalize_work_fields(data)
        values["input_artifacts"] = tuple(
            item if isinstance(item, ArtifactRef) else ArtifactRef.from_dict(item)
            for item in values.get("input_artifacts", ())
        )
        values["acceptance_checks"] = tuple(
            item if isinstance(item, AcceptanceCheck) else AcceptanceCheck.from_dict(item)
            for item in values.get("acceptance_checks", ())
        )
        values["expected_outputs"] = tuple(
            item if isinstance(item, ExpectedOutput) else ExpectedOutput.from_dict(item)
            for item in values.get("expected_outputs", ())
        )
        budget = values.get("budget")
        if not isinstance(budget, ExecutionBudget):
            values["budget"] = ExecutionBudget.from_dict(budget)
        for name in (
            "method_card_ids",
            "skill_ids",
            "dependencies",
            "boundaries",
        ):
            values[name] = _tuple_of_strings(values.get(name))
        return cls(**values)


@dataclass(frozen=True)
class ScientificPlan:
    """Ordered WorkOrders emitted by a planning component."""

    run_id: str
    user_request: str
    work_orders: tuple[WorkOrder, ...]
    rationale: str = ""
    retrieved_method_ids: tuple[str, ...] = ()
    schema_version: str = SCHEMA_VERSION
    research_context: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ScientificPlan":
        values = dict(data)
        values["work_orders"] = tuple(
            item if isinstance(item, WorkOrder) else WorkOrder.from_dict(item)
            for item in values.get("work_orders", ())
        )
        values["retrieved_method_ids"] = _tuple_of_strings(
            values.get("retrieved_method_ids")
        )
        return cls(**values)


@dataclass(frozen=True)
class WorkerReport:
    """Execution result with protocol, science and contract status separated."""

    run_id: str
    order_id: str
    protocol_status: str
    execution_status: str
    contract_compliance: str
    termination_reason: str
    summary: str
    evidence: Mapping[str, Any] = field(default_factory=dict)
    artifacts: tuple[ArtifactRef, ...] = ()
    validation_results: Mapping[str, Any] = field(default_factory=dict)
    errors: tuple[str, ...] = ()
    retryable: bool = False
    termination_detail: str = ""
    memory_path: str = ""
    notebook_path: str = ""
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "WorkerReport":
        values = dict(data)
        values["artifacts"] = tuple(
            item if isinstance(item, ArtifactRef) else ArtifactRef.from_dict(item)
            for item in values.get("artifacts", ())
        )
        values["errors"] = _tuple_of_strings(values.get("errors"))
        return cls(**values)
