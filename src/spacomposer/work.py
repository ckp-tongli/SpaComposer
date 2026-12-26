"""Execution adapter for scientific work orders."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, replace
from pathlib import Path
import re
from time import monotonic
from typing import Any

from .act_validation import validate_outputs
from .contracts import FINDINGS_OUTPUT, ScientificPlan, WorkerReport, WorkOrder
from .handoff import execution_validator
from .skills import SkillSpec, load_skills


def _skill_context(order: WorkOrder, skills: dict[str, SkillSpec]) -> str:
    """Send only selected documents, preserving their full text and code blocks."""
    return json.dumps({key: skills[key].body for key in order.skill_ids}, ensure_ascii=False)


class OpenHandsAdapter:
    def __init__(self, output_directory: Path, analysis_python: Path, model: str):
        self.directory = output_directory.resolve()
        self.interpreter = analysis_python.resolve(strict=True)
        if not self.interpreter.is_file():
            raise ValueError("--analysis-python must name a Python executable")
        self.model = model
        self.skills = load_skills()

    def execute(self, plan: ScientificPlan) -> dict[str, Any]:
        execution_validator().validate_plan(plan).raise_for_errors()
        reports: dict[str, WorkerReport] = {}
        for order in plan.work_orders:
            directory = self.directory / order.order_id
            directory.mkdir()
            missing = [dep for dep in order.dependencies if reports[dep].execution_status != "completed"]
            if missing:
                report = WorkerReport(
                    order.run_id, order.order_id, "completed", "blocked", "failed",
                    "dependency_failed", "Required upstream work did not pass.",
                    errors=tuple(missing),
                )
            else:
                report = self._run_order(plan, order, directory, reports)
            (directory / "report.json").write_text(
                json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            reports[order.order_id] = report
        return {
            "run_id": plan.run_id,
            "model": self.model,
            "success": all(report.execution_status == "completed" for report in reports.values()),
            "reports": [report.to_dict() for report in reports.values()],
        }

    def _run_order(
        self, plan: ScientificPlan, order: WorkOrder, directory: Path, reports: dict[str, WorkerReport],
    ) -> WorkerReport:
        from openhands.sdk import LLM, Agent, Conversation, Tool
        from openhands.sdk.event import ObservationEvent
        from ._openhands_tool import AnalysisObservation, RunAnalysisTool

        # Older plans can provide a supplemental note without changing their acceptance criteria.
        if not any(o.path == "findings.md" or o.output_id == "findings" for o in order.expected_outputs):
            order = replace(order, expected_outputs=(*order.expected_outputs, replace(FINDINGS_OUTPUT, required=False)))
        started = monotonic()
        timeout = order.budget.timeout_seconds or 300
        key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError("Set LLM_API_KEY or OPENAI_API_KEY for OpenHands")
        url = os.environ.get("LLM_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
        model = self.model if "/" in self.model else "openai/" + self.model
        tool_name = RunAnalysisTool.name
        context = order.to_dict()
        context["dependency_artifacts"] = {
            dep: [asdict(artifact) for artifact in reports[dep].artifacts] for dep in order.dependencies
        }
        (directory / "work_order.json").write_text(
            json.dumps(context, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        event_count = 0
        last_observation = ""
        attempt = None
        returncode = None
        last_valid_attempt: tuple[Path, str] | None = None

        def capture(event):
            nonlocal event_count, last_observation, attempt, returncode, last_valid_attempt
            if isinstance(event, ObservationEvent) and event.tool_name == tool_name:
                observation = event.observation
                event_count += 1
                last_observation = observation.text[:1000]
                if isinstance(observation, AnalysisObservation) and observation.attempt is not None:
                    attempt = directory / f"attempt-{observation.attempt:02d}"
                    returncode = observation.returncode
                    if returncode == 0 and not observation.is_error:
                        last_valid_attempt = (attempt, last_observation)

        llm = LLM(
            model=model, api_key=key, base_url=url,
            native_tool_calling=True, temperature=0, timeout=min(timeout, 60), num_retries=1,
            litellm_extra_body={"enable_thinking": False} if model.startswith("openai/qwen") and url else {},
        )
        agent = Agent(
            llm=llm,
            tools=[Tool(name=tool_name, params={
                "work_order": order.to_dict(),
                "interpreter": str(self.interpreter),
                "deadline": started + timeout,
            })],
            include_default_tools=[], tool_concurrency_limit=1,
        )
        conversation = Conversation(
            agent=agent, workspace=directory, persistence_dir=directory / "conversation",
            callbacks=[capture], max_iteration_per_run=order.budget.max_steps or 10,
            visualizer=None, delete_on_close=False,
        )
        prompt = (
            "Execute the scientific WorkOrder using the Python analysis tool. "
            "When the tool reports exit code 0 and 'Output checks passed.', stop making tool calls. "
            "Give a short final response naming the outputs, the main finding, and any material limitation.\n\n"
            "Use the WorkOrder's fixed parameters and acceptance checks. "
            "Use the linked plan and Skills as methodological guidance. Some examples use illustrative "
            "wrapper names. SpaComposer ships no analysis wrappers. Verify the installed public APIs. "
            "When the WorkOrder gives the needed fields and parameters, check the inputs, compute results, "
            "and write all required outputs in the first script. Keep routine data inspection inside that script. "
            "Use a separate inspection call only for a missing detail that prevents implementation. "
            "After resolving it, the next script should write all required outputs. "
            "In that same script, write a concise UTF-8 findings.md (about 150-300 words) using computed values at runtime. "
            "Describe the question, comparison, direction, units, sample counts, effect sizes and uncertainty "
            "where available. Include null or conflicting outcomes, robustness checks actually run, "
            "important limitations, and supporting output filenames or fields. Report numerical evidence "
            "behind plots. Label predictions explicitly. Never hard-code expected findings. "
            "For preparation, report only confirmed data properties and gaps. "
            "If a comparison cannot be computed, record the blocker and avoid a biological claim. "
            "For figures, favor a simple layout and check that every required group and stratum is plotted "
            "once in its intended panel.\n\n"
            "Read the execution spec from sys.argv[1] and treat inputs as read-only. "
            "Write the named outputs relative to the script working directory. Use documented APIs of the "
            "installed libraries and print a short result or diagnostic to stdout. For a sparse matrix, "
            "convert only the selected values to a dense array when needed. "
            "If a run fails, use the returned error to make the smallest correction within the same scientific "
            "design. Submit a complete script again because each attempt starts in a fresh directory. "
            "If a required input or assumption is missing, explain the specific blocker.\n\n"
            f"Research context and question\n{plan.user_request}\n\n"
            f"Data profile\n{json.dumps(plan.research_context.get('data_profile', {}), ensure_ascii=False)}\n\n"
            f"WorkOrder\n{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
            f"Thinker rationale\n{plan.rationale}\n\n"
            f"Selected Skills\n{_skill_context(order, self.skills)}"
        )
        failure = ""
        try:
            conversation.send_message(prompt)
            conversation.run()
        except Exception as exc:
            error = str(exc).replace(key, "[REDACTED]")
            failure = f"{type(exc).__name__}: {re.sub(r'sk-[A-Za-z0-9_.-]{10,}', '[REDACTED]', error)[:800]}"
        finally:
            status = str(conversation.state.execution_status)
            conversation.close()
        if last_valid_attempt is not None:
            attempt, last_observation = last_valid_attempt
            returncode = 0
        artifacts, checks, errors = validate_outputs(order, attempt)
        if returncode != 0:
            errors.insert(0, f"Analysis script did not exit successfully (exit code {returncode}).")
        if failure:
            errors.append(failure)
        return WorkerReport(
            run_id=order.run_id,
            order_id=order.order_id,
            protocol_status="failed" if failure else "completed",
            execution_status="failed" if errors else "completed",
            contract_compliance="failed" if errors else "passed",
            termination_reason="error" if errors else "validated_outputs",
            summary=last_observation or "OpenHands returned no analysis observation.",
            evidence={
                "conversation_status": status,
                "tool_observations": event_count,
                "returncode": returncode,
                "elapsed_seconds": round(monotonic() - started, 3),
                "attempt_directory": str(attempt) if attempt else None,
            },
            artifacts=artifacts,
            validation_results=checks,
            errors=tuple(errors),
        )
