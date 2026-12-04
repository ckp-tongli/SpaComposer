"""Optional execution boundary.

The public package generates and validates plans. An external Worker can consume
the serializable plan contract through this protocol without becoming part of
the planning benchmark or its model prompts.
"""

from __future__ import annotations

from typing import Mapping, Protocol

from .contracts import ScientificPlan


class ExecutionAdapter(Protocol):
    """One-way consumer interface for an optional execution backend."""

    def execute(self, plan: ScientificPlan) -> Mapping[str, object]: ...
