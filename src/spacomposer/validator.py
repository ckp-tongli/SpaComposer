"""Strict but registry-agnostic validation for orchestration contracts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .contracts import SCHEMA_VERSION, ScientificPlan, WorkOrder, WorkerReport


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True)
class ContractValidationResult:
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def valid(self) -> bool:
        return not self.errors

    def raise_for_errors(self) -> None:
        if self.errors:
            raise ValueError("Invalid contract: " + "; ".join(self.errors))


class ContractValidator:
    """Validate contracts against optional catalogs supplied by the application.

    Empty catalogs mean that referential checks are deferred, keeping the
    contracts independent from a particular planner or execution backend.
    """

    def __init__(
        self,
        *,
        method_ids: Iterable[str] = (),
        skill_ids: Iterable[str] = (),
        toolset_ids: Iterable[str] = (),
        tool_ids: Iterable[str] = (),
    ) -> None:
        self.method_ids = frozenset(method_ids)
        self.skill_ids = frozenset(skill_ids)
        self.toolset_ids = frozenset(toolset_ids)
        self.tool_ids = frozenset(tool_ids)

    @staticmethod
    def _check_id(value: str, field: str, errors: list[str]) -> None:
        if not _ID.fullmatch(value):
            errors.append(f"{field} has invalid identifier {value!r}")

    @staticmethod
    def _unknown(values: Iterable[str], catalog: frozenset[str]) -> set[str]:
        return set(values).difference(catalog) if catalog else set()

    def validate_work_order(self, order: WorkOrder) -> ContractValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        for value, field in ((order.run_id, "run_id"), (order.order_id, "order_id")):
            self._check_id(value, field, errors)
        if order.schema_version != SCHEMA_VERSION:
            errors.append(
                f"unsupported schema_version {order.schema_version!r}; expected {SCHEMA_VERSION!r}"
            )
        if not order.objective.strip():
            errors.append("objective must not be empty")
        if not order.task_kind.strip():
            errors.append("task_kind must not be empty")
        if not order.input_artifacts:
            errors.append("at least one input_artifact is required")
        if not order.skill_ids:
            errors.append("at least one skill_id is required")
        if not order.toolset_ids:
            errors.append("at least one toolset_id is required")
        for artifact in order.input_artifacts:
            self._check_id(artifact.artifact_id, "artifact_id", errors)
            if not artifact.uri.strip():
                errors.append(f"artifact {artifact.artifact_id!r} has an empty uri")
        for group, label in (
            (order.method_card_ids, "method_card_ids"),
            (order.skill_ids, "skill_ids"),
            (order.toolset_ids, "toolset_ids"),
            (order.allowed_tools, "allowed_tools"),
        ):
            if len(group) != len(set(group)):
                errors.append(f"{label} contains duplicates")
        check_ids = [item.check_id for item in order.acceptance_checks]
        output_ids = [item.output_id for item in order.expected_outputs]
        if len(check_ids) != len(set(check_ids)):
            errors.append("acceptance check ids must be unique")
        if len(output_ids) != len(set(output_ids)):
            errors.append("expected output ids must be unique")
        references = (
            (order.method_card_ids, self.method_ids, "methods"),
            (order.skill_ids, self.skill_ids, "skills"),
            (order.toolset_ids, self.toolset_ids, "toolsets"),
            (order.allowed_tools, self.tool_ids, "tools"),
        )
        for values, catalog, label in references:
            unknown = self._unknown(values, catalog)
            if unknown:
                errors.append(f"unknown {label}: {sorted(unknown)}")
        if order.budget.max_steps is not None and order.budget.max_steps < 1:
            errors.append("budget.max_steps must be at least 1 or None")
        if order.budget.timeout_seconds is not None and order.budget.timeout_seconds <= 0:
            errors.append("budget.timeout_seconds must be positive or None")
        if order.budget.max_retries < 0:
            errors.append("budget.max_retries must be non-negative")
        if not order.acceptance_checks:
            warnings.append("work order has no acceptance checks")
        if not order.expected_outputs:
            warnings.append("work order has no expected outputs")
        return ContractValidationResult(tuple(errors), tuple(warnings))

    def validate_plan(self, plan: ScientificPlan) -> ContractValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        self._check_id(plan.run_id, "run_id", errors)
        if plan.schema_version != SCHEMA_VERSION:
            errors.append(f"unsupported plan schema_version {plan.schema_version!r}")
        if not plan.user_request.strip():
            errors.append("user_request must not be empty")
        if not plan.work_orders:
            errors.append("plan must contain at least one work order")
        unknown_retrieved = self._unknown(plan.retrieved_method_ids, self.method_ids)
        if unknown_retrieved:
            errors.append(
                f"plan reports unknown retrieved methods: {sorted(unknown_retrieved)}"
            )
        order_ids = [order.order_id for order in plan.work_orders]
        if len(order_ids) != len(set(order_ids)):
            errors.append("work order ids must be unique")
        known_orders = set(order_ids)
        completed: set[str] = set()
        for order in plan.work_orders:
            result = self.validate_work_order(order)
            errors.extend(f"{order.order_id}: {item}" for item in result.errors)
            warnings.extend(f"{order.order_id}: {item}" for item in result.warnings)
            if order.run_id != plan.run_id:
                errors.append(f"{order.order_id}: run_id does not match the plan")
            unknown_dependencies = set(order.dependencies).difference(known_orders)
            if unknown_dependencies:
                errors.append(
                    f"{order.order_id}: unknown dependencies {sorted(unknown_dependencies)}"
                )
            forward_dependencies = set(order.dependencies).difference(completed)
            if forward_dependencies:
                errors.append(
                    f"{order.order_id}: dependencies must precede the order: "
                    f"{sorted(forward_dependencies)}"
                )
            completed.add(order.order_id)
        return ContractValidationResult(tuple(errors), tuple(warnings))

    def validate_worker_report(
        self, report: WorkerReport, order: WorkOrder | None = None
    ) -> ContractValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        self._check_id(report.run_id, "run_id", errors)
        self._check_id(report.order_id, "order_id", errors)
        if report.schema_version != SCHEMA_VERSION:
            errors.append(f"unsupported report schema_version {report.schema_version!r}")
        if order is not None:
            if report.run_id != order.run_id or report.order_id != order.order_id:
                errors.append("report identity does not match its work order")
            missing_checks = {
                check.check_id
                for check in order.acceptance_checks
                if check.required and check.check_id not in report.validation_results
            }
            if missing_checks:
                errors.append(f"required acceptance checks not reported: {sorted(missing_checks)}")
        if not report.summary.strip():
            warnings.append("worker report has an empty summary")
        return ContractValidationResult(tuple(errors), tuple(warnings))
