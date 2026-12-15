"""OpenHands tool for writing and running a Python analysis locally."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
from time import monotonic

from openhands.sdk.tool import register_tool
from openhands.sdk.tool.tool import Action, Observation, ToolDefinition, ToolExecutor
from pydantic import Field

from .act_validation import validate_outputs
from .contracts import WorkOrder


class AnalysisAction(Action):
    source: str = Field(description="Complete Python source for analysis.py", min_length=1)


class AnalysisObservation(Observation):
    attempt: int | None = None
    returncode: int | None = None


class AnalysisExecutor(ToolExecutor):
    def __init__(self, directory: Path, interpreter: Path, order: WorkOrder, deadline: float):
        self.directory = directory
        self.interpreter = interpreter
        self.order = order
        self.deadline = deadline
        self.attempts = 0

    def __call__(self, action: AnalysisAction, conversation=None) -> AnalysisObservation:
        remaining = self.deadline - monotonic()
        if remaining <= 0 or self.attempts > self.order.budget.max_retries:
            return AnalysisObservation.from_text("Analysis budget exhausted.", is_error=True)

        self.attempts += 1
        attempt = self.directory / f"attempt-{self.attempts:02d}"
        attempt.mkdir()
        script = attempt / "analysis.py"
        script.write_text(action.source, encoding="utf-8")
        env = {
            k: v for k, v in os.environ.items()
            if not any(word in k.upper() for word in ("API_KEY", "TOKEN", "SECRET", "PASSWORD"))
        }
        env.pop("PYTHONPATH", None)
        env["PYTHONUTF8"] = "1"
        env["MPLBACKEND"] = "Agg"
        prefix = self.interpreter.parent
        env["PATH"] = os.pathsep.join([
            str(prefix), str(prefix / "Scripts"), str(prefix / "Library" / "bin"),
            env.get("PATH", ""),
        ])
        try:
            with (attempt / "stdout.log").open("wb") as stdout, (attempt / "stderr.log").open("wb") as stderr:
                completed = subprocess.run(
                    [str(self.interpreter), "-B", str(script), str(self.directory / "work_order.json")],
                    cwd=attempt, env=env, stdout=stdout, stderr=stderr,
                    timeout=remaining, check=False,
                )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return AnalysisObservation.from_text(
                f"{type(exc).__name__}: {exc}", is_error=True, attempt=self.attempts,
            )

        _, _, errors = validate_outputs(self.order, attempt)
        returncode = completed.returncode
        message = [f"Attempt {self.attempts} exited with code {returncode}."]
        if errors:
            message.extend(errors)
        elif returncode == 0:
            message.append("Output checks passed.")
        log_names = ("stdout.log", "stderr.log") if returncode else ("stdout.log",)
        for name in log_names:
            with (attempt / name).open("rb") as stream:
                stream.seek(max(0, (attempt / name).stat().st_size - 1800))
                tail = stream.read().decode("utf-8", errors="replace").strip()
            if tail:
                message.append(f"{name}\n{tail}")
        return AnalysisObservation.from_text(
            "\n".join(message), is_error=returncode != 0 or bool(errors),
            attempt=self.attempts, returncode=returncode,
        )


class RunAnalysisTool(ToolDefinition[AnalysisAction, AnalysisObservation]):
    @classmethod
    def create(cls, conv_state, *, work_order: dict, interpreter: str, deadline: float):
        return [
            cls(
                description="Save and run a complete Python analysis in a new attempt directory. The "
                "script receives the absolute WorkOrder JSON path as sys.argv[1]. Its working "
                "directory is where it must write the expected files. Returns bounded logs and "
                "output validation so the script can be corrected on the next attempt.",
                action_type=AnalysisAction,
                observation_type=AnalysisObservation,
                executor=AnalysisExecutor(
                    Path(conv_state.workspace.working_dir), Path(interpreter),
                    WorkOrder.from_dict(work_order), deadline,
                ),
            ),
        ]


register_tool(RunAnalysisTool.name, RunAnalysisTool)
