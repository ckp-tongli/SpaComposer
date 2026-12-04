"""Small reusable lifecycle primitives for orchestration-level agents.

The existing Worker keeps its own CodeAct lifecycle.  These types are for
other independently replaceable agents (Thinker, future Analyst/Critic) and do
not depend on Worker memory, tools, or Jupyter.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field, is_dataclass
from enum import Enum
from typing import Any, Generic, Mapping, TypeVar


OutputT = TypeVar("OutputT")


class AgentTerminationReason(str, Enum):
    COMPLETED = "completed"
    NO_EXECUTION = "no_execution"
    TIMEOUT = "timeout"
    STEP_LIMIT = "step_limit"
    TOOL_LIMIT = "tool_limit"
    NO_PROGRESS = "no_progress"
    ERROR = "error"


@dataclass(frozen=True)
class AgentBudget:
    max_steps: int = 12
    timeout_seconds: float | None = 120.0
    max_tool_calls: int = 8
    max_context_chars: int = 60_000

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        if self.timeout_seconds is not None and self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive or None")
        if self.max_tool_calls < 1:
            raise ValueError("max_tool_calls must be at least 1")
        if self.max_context_chars < 1000:
            raise ValueError("max_context_chars must be at least 1000")


@dataclass(frozen=True)
class AgentNoProgressConfig:
    max_repeated_action: int = 3
    max_no_novelty: int = 3
    max_repeated_error: int = 3

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if value < 2:
                raise ValueError(f"{name} must be at least 2")


@dataclass(frozen=True)
class AgentTerminationDecision:
    should_stop: bool = False
    reason: AgentTerminationReason | None = None
    detail: str = ""


@dataclass(frozen=True)
class AgentStep:
    step_number: int
    action: str
    arguments: Mapping[str, Any] = field(default_factory=dict)
    observation: Mapping[str, Any] = field(default_factory=dict)
    error: str = ""
    new_item_ids: tuple[str, ...] = ()
    started_at: float = 0.0
    ended_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRunResult(Generic[OutputT]):
    output: OutputT | None
    success: bool
    status: str
    termination_reason: str
    termination_detail: str
    steps: tuple[AgentStep, ...] = ()
    elapsed_seconds: float = 0.0
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        output = self.output
        if hasattr(output, "to_dict"):
            output = output.to_dict()
        elif is_dataclass(output):
            output = asdict(output)
        return {
            "output": output,
            "success": self.success,
            "status": self.status,
            "termination_reason": self.termination_reason,
            "termination_detail": self.termination_detail,
            "steps": [step.to_dict() for step in self.steps],
            "elapsed_seconds": self.elapsed_seconds,
            "metadata": dict(self.metadata),
        }


class AgentLoopGuard:
    """Budget and conservative no-progress checks shared by loop agents."""

    def __init__(
        self,
        budget: AgentBudget,
        no_progress: AgentNoProgressConfig | None = None,
    ) -> None:
        self.budget = budget
        self.no_progress = no_progress or AgentNoProgressConfig()
        self.started_at = time.monotonic()
        self._last_action = ""
        self._repeated_action = 0
        self._no_novelty = 0
        self._last_error = ""
        self._repeated_error = 0

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    def remaining_seconds(self) -> float | None:
        if self.budget.timeout_seconds is None:
            return None
        return self.budget.timeout_seconds - self.elapsed_seconds

    def check_limits(
        self,
        *,
        completed_steps: int,
        tool_calls: int,
        include_tool_limit: bool = True,
    ) -> AgentTerminationDecision:
        if (
            self.budget.timeout_seconds is not None
            and self.elapsed_seconds >= self.budget.timeout_seconds
        ):
            return AgentTerminationDecision(
                True,
                AgentTerminationReason.TIMEOUT,
                f"Agent timeout reached after {self.elapsed_seconds:.2f}s.",
            )
        if completed_steps >= self.budget.max_steps:
            return AgentTerminationDecision(
                True,
                AgentTerminationReason.STEP_LIMIT,
                f"Agent step limit reached ({self.budget.max_steps}).",
            )
        if include_tool_limit and tool_calls >= self.budget.max_tool_calls:
            return AgentTerminationDecision(
                True,
                AgentTerminationReason.TOOL_LIMIT,
                f"Agent tool-call limit reached ({self.budget.max_tool_calls}).",
            )
        return AgentTerminationDecision()

    def observe(
        self,
        *,
        action: str,
        arguments: Mapping[str, Any],
        made_progress: bool,
        error: str = "",
    ) -> AgentTerminationDecision:
        signature = json.dumps(
            {"action": action, "arguments": arguments},
            ensure_ascii=True,
            sort_keys=True,
            default=repr,
        )
        if signature == self._last_action:
            self._repeated_action += 1
        else:
            self._last_action = signature
            self._repeated_action = 1

        self._no_novelty = 0 if made_progress else self._no_novelty + 1

        error_signature = _normalize_error(error)
        if error_signature:
            if error_signature == self._last_error:
                self._repeated_error += 1
            else:
                self._last_error = error_signature
                self._repeated_error = 1
        else:
            self._last_error = ""
            self._repeated_error = 0

        checks = (
            (
                self._repeated_action,
                self.no_progress.max_repeated_action,
                "the same action and arguments repeated",
            ),
            (
                self._no_novelty,
                self.no_progress.max_no_novelty,
                "consecutive steps added no new information",
            ),
            (
                self._repeated_error,
                self.no_progress.max_repeated_error,
                "the same error repeated",
            ),
        )
        for value, limit, label in checks:
            if value >= limit:
                return AgentTerminationDecision(
                    True,
                    AgentTerminationReason.NO_PROGRESS,
                    f"No progress: {label} {value} times.",
                )
        return AgentTerminationDecision()


_SPACE_RE = re.compile(r"\s+")
_NUMBER_RE = re.compile(r"\b\d+\b")


def _normalize_error(error: str) -> str:
    if not error:
        return ""
    return _SPACE_RE.sub(" ", _NUMBER_RE.sub("#", error)).strip().lower()
