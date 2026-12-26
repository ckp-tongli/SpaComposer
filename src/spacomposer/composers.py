"""Modular planning composers for virtual-tissue research.

This module is deliberately separate from :mod:`spacomposer.thinker`.  The
historical Thinker flow remains available for benchmark compatibility, while
the Composer flow gives callers explicit or adaptive control over Build,
Space, Time, and Virtual Experiment planning.  It only produces planning
artifacts.  Execution remains the responsibility of ``spacomposer.work``.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import asdict
from typing import Any, Iterable, Mapping, Sequence

from .contracts import ArtifactRef, ExecutionBudget
from .lifecycle import AgentBudget, AgentRunResult, AgentStep
from .skills import load_skills
from .thinker import ThinkerDirectResponse, UnitCatalog, _clip


class _IncompletePlan(ValueError):
    """A valid response that cannot support the requested planning scope."""

    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason


def has_analysis_content(item: Mapping[str, Any]) -> bool:
    """Ignore empty model placeholders, even if they carry an ID."""
    for key in ("analysis", "calculation", "intervention", "unit_ids", "skill_ids"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return True
        if isinstance(value, (list, dict)) and value:
            return True
    return False


COMPOSER_SYSTEM = """You are the planning component of a Co-Scientist for complex tissue modelling and virtual experiments.
The planner works with biological data and scientific questions. It does not
execute code, inspect a local file directly, or claim that an analysis has run.
Separate observed data, derived representations, inferred quantities, model
predictions, and measurements. Preserve the distinction between association
and causation, spatial proximity and communication, pseudotime and measured
time, and cells and biological replicates.

Analysis Units and Skills are optional scientific guidance. Use a Unit only
when its inputs and outputs fit the supplied context. Do not invent data,
metadata, software availability, or validation results. State missing inputs
and uncertainty explicitly. The output is a proposal for a human researcher.
"""


ROUTER_PROMPT = COMPOSER_SYSTEM + """
Stage: composer.route. Decide which planning components are useful for this
request. Available components are build, space, time, and experiment. Build
checks and prepares the tissue representation. Space and time are independent
analysis sub-composers. Experiment designs a prospective or model-conditional
intervention. Do not select every component by default. Select only components
supported by the question and data context. A broad virtual-tissue request
may select build plus one or both analysis axes. An experiment request may
select build and experiment, adding an analysis axis only when it provides
needed evidence.

Prefer this JSON shape for handoff:
{"components":["build|space|time|experiment"],"reason":"...",
"uncertainties":["..."]}
"""


BUILD_PROMPT = COMPOSER_SYSTEM + """
Stage: composer.build. Build a reusable specification of the tissue
representation and its readiness for downstream analysis. This stage is about
materials and constraints, not biological findings. Inventory available data,
modalities, coordinate and section information, labels, conditions, time
variables, sample-level replication, paired measurements, and reference
resources. Specify derived materials that can be constructed, required
materials that need confirmation, and unavailable materials that limit claims.
Keep data preparation separate from downstream biological analysis. Treat
virtual_tissue_construction as a Build step only when it creates a reusable
representation. Prefer this JSON shape for handoff:
{
  "composer":"build",
  "tissue_object":"...",
  "available_materials":[{"name":"...","status":"available|inferred","evidence":"..."}],
  "derived_materials":[{"name":"...","from":["..."],"purpose":"..."}],
  "required_materials":[{"name":"...","reason":"..."}],
  "unavailable_materials":[{"name":"...","impact":"..."}],
  "preparation_plan":[{"step":"...","unit_ids":["known id"],"output":"...","condition":"..."}],
  "replication_structure":"...",
  "capability_profile":{"spatial":"supported|conditional|unsupported","temporal":"supported|conditional|unsupported","multimodal":"supported|conditional|unsupported","three_dimensional":"supported|conditional|unsupported","perturbation":"supported|model_conditional|unsupported"},
  "readiness":"ready|conditional|insufficient",
  "uncertainty":["..."]
}
"""


AXIS_MIN, AXIS_MAX = 6, 10
PLAN_MIN, PLAN_MAX = 8, 10

UNIT_SELECT_PROMPT = COMPOSER_SYSTEM + f"""
Choose enough relevant methods to support {AXIS_MIN}-{AXIS_MAX} distinct candidate chains
in the next call. This target counts chains, not Units. Units can be reused.
""" + """
This is the first of two calls for the requested Composer. Analyze the research
question, supplied data, Build specification, and any upstream analysis plans.
Identify answerable subquestions and evidence gaps, then select known Analysis
Unit IDs from unit_summaries. Explain each Unit's relevance to the question.
Do not compose candidates, prescribe Unit-to-Unit relations, rank plans, or
execute anything in this stage. Preparation Units may be selected as guidance
but are prerequisites, not independent scientific findings. Do not select a
Unit solely because its name matches the axis. Choose only useful Units.
Distinguish a missing prerequisite (conditional) from a scientifically
unsupported axis. If unsupported, return no selected_units and explain why.
Prefer a short JSON object with question_analysis, evidence_gaps, support_status
and selected_units. Each choice can be a Unit ID or an object giving its unit_id
and reason. A concise explanation with the exact IDs is also fine. Keep the
focus on the scientific question. Leave preparation to Build where possible.
"""

SPACE_SELECT_PROMPT = UNIT_SELECT_PROMPT + """
Stage: composer.analysis.space.unit_select. Identify spatial questions and
the additional evidence they need. Check coordinates, resolution, spatial
context, section structure and biological replication. Select Units useful
for those questions without equating proximity with communication or causality.
"""

TIME_SELECT_PROMPT = UNIT_SELECT_PROMPT + """
Stage: composer.analysis.time.unit_select. Identify temporal or trajectory
questions and the evidence they need. Distinguish measured time, stage,
pseudotime, velocity and spatial distance. Do not infer individual-cell tracking
from destructive samples. State the time axis and replication limitations.
"""

EXPERIMENT_SELECT_PROMPT = UNIT_SELECT_PROMPT + """
Stage: composer.experiment.unit_select. Use upstream analysis plans as proposed
evidence, not completed findings. Identify missing intervention, counterfactual,
control and validation evidence. Select Units useful for a virtual or prospective
experiment. Without perturbation data or a compatible calibrated model, mark
quantitative predictions conditional and distinguish them from measurements.
"""

CANDIDATE_REFERENCE_PROMPT = f"""
Generate {AXIS_MIN}-{AXIS_MAX} distinct candidates for this component, strongest first.
Aim for at least {PLAN_MIN} where feasible so a single component can support the final plan.
Vary the scientific question, evidence, contrast or validation strategy. Avoid
cosmetic variants. If fewer than {AXIS_MIN} are defensible, explain the shortfall.
Use a unique candidate ID prefixed by the axis for each chain.
This is the second call for this Composer. Use unit_selection to address the
subquestions and evidence gaps. selected_unit_cards contains the full cards
for the Units selected in the first call. Respect their inputs, preconditions,
outputs and limits. Write each candidate as a coherent natural-language
analysis chain or research design. There is no required Unit count, fixed
Unit sequence, graph, relation vocabulary, or Unit-plus-Unit formula.
For every candidate, name the exact selected Analysis Unit IDs that informed
it and, where useful, explain why. Use a concise response. For easy handoff,
prefer a JSON object with a candidates list. Each item can simply contain
candidate_id, analysis (free prose) and unit_ids. Optional unit_references
can pair each unit_id with a reason. Other fields are welcome as relevant.
Use only selected cards and avoid padding the list with redundant designs.
"""

SPACE_PROMPT = COMPOSER_SYSTEM + CANDIDATE_REFERENCE_PROMPT + """
Stage: composer.analysis.space. Propose distinct spatial analyses supported
by the Build context. Explain the materials, scientific purpose, calculation,
expected evidence, alternatives, replication, validation and limitations in
natural language. Do not equate spatial proximity with communication or causation.
"""

TIME_PROMPT = COMPOSER_SYSTEM + CANDIDATE_REFERENCE_PROMPT + """
Stage: composer.analysis.time. Propose distinct temporal or trajectory analyses
supported by the data. Identify the axis and explain the comparison, expected
evidence, alternatives, replication, validation and limitations. Keep destructive
cross-sectional sampling distinct from longitudinal cell tracking.
"""

EXPERIMENT_PROMPT = COMPOSER_SYSTEM + CANDIDATE_REFERENCE_PROMPT + """
Stage: composer.experiment. Propose virtual or prospective designs grounded in
the Build specification and any upstream proposals. Discuss intervention scope,
controls, estimand, response variables, uncertainty and validation. Clearly
distinguish model predictions from measurements. Where perturbation data or a
calibrated model are unavailable, explicitly make the design conditional.
"""

JUDGE_PROMPT = COMPOSER_SYSTEM + f"""
Stage: composer.synthesis. Review only the supplied Build specification and
the candidates from selected Space, Time, and Experiment components.
Select {PLAN_MIN}-{PLAN_MAX} distinct candidate IDs IN TOTAL across the combined pool.
Rank the strongest complementary candidates first. Cover the requested
directions when supported. Favor incremental evidence over redundant plans.
Build does not count. Keep conditional candidates when limitations are clear.
If fewer than {PLAN_MIN} distinct defensible chains exist, select all suitable ones
and explain the shortfall in synthesis_notes. Never invent IDs or pad the list.
""" + """
Prefer this JSON shape for handoff:
{"selected_candidates":[{"candidate_id":"...","rank":1,"reason":"..."}],
"rejected_candidates":[{"candidate_id":"...","reason":"..."}],
"synthesis_notes":"..."}
"""


REPORT_PROMPT = COMPOSER_SYSTEM + """
Stage: composer.report. Write a concise Markdown research proposal from the
Build specification and selected candidates. Treat the original user request
and data_profile as authoritative when an intermediate plan adds assumptions.
Preserve the exact units of replication and denominators in the profile.
Do not infer sample counts per stage from totals per donor, or raw data
availability from normalized data. List unconfirmed inputs as missing.
Use this order:

# Virtual tissue research proposal
## Scientific objective
## Build specification
## Analysis Composer
### Spatial analysis
### Temporal analysis
## Virtual Experiment Composer
## Integrated interpretation
## Uncertainty and next decisions

Give each selected candidate its own identifiable entry with its exact ID.
Cover every selected plan once, without merging, adding or dropping entries.
For each selected candidate, briefly identify its referenced Analysis Units
and how they inform the proposed analysis. No fixed Unit-combination format
is required.
Include only sections supported by the selected components. State what is
available, what must be derived, and what is missing. Keep every candidate ID
traceable. Explain expected evidence, alternative explanations, statistical
constraints, and validation. Clearly label model predictions and prospective
measurements. Do not claim execution or invent results.
"""


def _decision(raw: str, key: str, choices: Iterable[str]) -> dict[str, Any]:
    """Accept an object, list or an explicit selection in text."""
    data = ComposerAgent._intermediate(raw, key)
    entries = data.get(key, [])
    if isinstance(entries, str):
        entries = [choice for choice in choices if re.search(
            rf"(?<![\w-]){re.escape(choice)}(?![\w-])", entries, re.I)]
    if isinstance(entries, Mapping):
        entries = [entries]
    if not isinstance(entries, list):
        entries = []
    data[key] = entries
    return data


class ComposerAgent:
    """Adaptive or manually selected planning pipeline.

    ``ComposerAgent`` does not import or modify the OpenHands adapter. Its
    output is a report plus auditable metadata that can later be compiled into
    the existing execution contracts.
    """

    DEFAULT_CONTEXT_CHARS = 600_000
    VALID_COMPONENTS = ("build", "space", "time", "experiment")

    def __init__(
        self,
        model: Any,
        *,
        units_path: str | None = None,
        skills_dir: str | None = None,
        thinking_budget: AgentBudget | None = None,
    ) -> None:
        self.model = model
        self.units = UnitCatalog(units_path)
        self.skills = load_skills(skills_dir)
        self.skill_directory = [
            {"skill_id": spec.name, "description": _clip(spec.description, 280)}
            for spec in self.skills.values()
        ]
        self.thinking_budget = thinking_budget or AgentBudget(
            max_steps=14, max_tool_calls=1, timeout_seconds=1000.0,
            max_context_chars=self.DEFAULT_CONTEXT_CHARS,
        )

    def _summaries(self, *, classes: set[str] | None = None) -> list[dict[str, Any]]:
        rows = self.units.summaries()
        return [row for row in rows if classes is None or row.get("class") in classes]

    @staticmethod
    def _json(text: str) -> dict[str, Any]:
        decoder = json.JSONDecoder()
        for index, char in enumerate(text):
            if char != "{":
                continue
            try:
                value, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
        raise ValueError("composer response does not contain a JSON object")

    @staticmethod
    def _intermediate(raw: str, key: str) -> dict[str, Any]:
        """Accept JSON objects, bare lists, and narrative handoffs."""
        text = raw.strip()
        if text.startswith("```"):
            text = text.partition("\n")[2].rsplit("```", 1)[0].strip()
        try:
            value = json.loads(text)
        except ValueError:
            try:
                return ComposerAgent._json(text)
            except ValueError:
                if key == "selected_units":
                    return {key: text, "question_analysis": text}
                return {key: text}
        return value if isinstance(value, dict) else {key: value}

    @staticmethod
    def _references(raw: Any, allowed: Iterable[str]) -> list[dict[str, Any]]:
        """Normalize explicit citations without inferring an uncited Unit."""
        ids = {key.lower(): key for key in allowed}
        result: dict[str, dict[str, Any]] = {}
        entries = raw if isinstance(raw, list) else [raw]
        for entry in entries:
            if isinstance(entry, Mapping):
                name = entry.get("unit_id") or entry.get("id") or entry.get("unit")
                if not name:
                    for key, reason in entry.items():
                        if key.lower() in ids:
                            unit_id = ids[key.lower()]
                            result[unit_id] = {"unit_id": unit_id, "reason": str(reason)}
                    continue
            else:
                name = entry
            for token in re.findall(r"[a-zA-Z0-9_]+", str(name)):
                unit_id = ids.get(token.lower())
                if unit_id and unit_id not in result:
                    details = dict(entry) if isinstance(entry, Mapping) else {}
                    result[unit_id] = {**details, "unit_id": unit_id}
        return list(result.values())

    def _selection(self, data: Mapping[str, Any]) -> dict[str, Any]:
        status = str(data.get("support_status") or "conditional").strip().lower()
        entries = data.get("selected_units") or data.get("selected_unit_ids") or data.get("unit_ids") or data.get("units") or data.get("selection")
        selected = self._references(entries, self.units.cards)
        return {**data, "support_status": status, "selected_units": selected,
                "selected_unit_ids": [entry["unit_id"] for entry in selected]}

    @classmethod
    def _candidate_references(cls, item: Mapping[str, Any], allowed: set[str],
                              analysis_units: set[str]) -> dict[str, Any]:
        analysis = next((item[k] for k in ("analysis", "plan_text", "description", "chain", "calculation")
                         if isinstance(item.get(k), str) and item[k].strip()), "")
        if not analysis:
            raise ValueError("Missing analysis text")
        refs = cls._references(item.get("unit_references"), allowed)
        if not refs:
            refs = cls._references(item.get("unit_ids") or item.get("units") or analysis, allowed)
        if not any(r["unit_id"] in analysis_units for r in refs):
            raise ValueError("Missing Analysis Unit citation or unselected Unit")
        return {**item, "analysis": analysis, "unit_references": refs,
                "unit_ids": [r["unit_id"] for r in refs]}

    @staticmethod
    def _fit_messages(stage: str, prompt: str, payload: dict[str, Any], limit: int):
        """Keep complete handoffs whenever possible. Shorten only long prose on overflow."""
        def encode(data):
            return json.dumps(data, ensure_ascii=False, separators=(",", ":"))

        def shorten(value, width, key=""):
            if isinstance(value, Mapping):
                return {k: shorten(v, width, k) for k, v in value.items()}
            if isinstance(value, list):
                return [shorten(v, width, key) for v in value]
            if isinstance(value, str) and not key.endswith(("_id", "_ids")) and key != "id":
                return _clip(value, width)
            return value

        raw = encode(payload)
        original = len(prompt) + len(raw)
        for width in (16000, 8000, 4000, 2000, 1000, 500, 250, 125):
            if len(prompt) + len(raw) <= limit:
                break
            # Keep the original question and the full selected Unit cards intact.
            raw = encode({k: v if k in {"user_request", "selected_unit_cards", "stage", "run_id"}
                          else shorten(v, width) for k, v in payload.items()})
        size = len(prompt) + len(raw)
        if size > limit:
            raise ValueError(f"{stage} needs {size} characters after compression, budget {limit}")
        return [{"role": "system", "content": prompt}, {"role": "user", "content": raw}], original, size

    @classmethod
    def _normalize_components(cls, values: Iterable[str]) -> list[str]:
        aliases = {
            "analysis": ("space", "time"),
            "analysis_space": ("space",),
            "analysis_time": ("time",),
            "virtual_experiment": ("experiment",),
            "all": cls.VALID_COMPONENTS,
        }
        result: list[str] = []
        for value in values:
            key = str(value).strip().lower().replace("-", "_")
            expanded = aliases.get(key, (key,))
            for item in expanded:
                if item in cls.VALID_COMPONENTS and item not in result:
                    result.append(item)
        return result

    def _manual_components(self, mode: str) -> list[str]:
        if mode == "adaptive":
            return []
        if mode == "all":
            return list(self.VALID_COMPONENTS)
        values = [part for part in mode.replace("+", ",").split(",") if part.strip()]
        result = self._normalize_components(values)
        if not result:
            raise ValueError(f"unknown composer mode: {mode}")
        # Analysis and experiment need a Build boundary when no upstream
        # specification was supplied. This adds only the required prerequisite.
        if any(item in result for item in ("space", "time", "experiment")) and "build" not in result:
            result.insert(0, "build")
        return result

    def _context(
        self,
        request: str,
        artifacts: tuple[ArtifactRef, ...],
        profile: Mapping[str, Any],
        components: Sequence[str],
        build: Mapping[str, Any] | None = None,
        analyses: Sequence[Mapping[str, Any]] = (),
    ) -> dict[str, Any]:
        return {
            "user_request": request,
            "input_artifacts": [asdict(item) for item in artifacts],
            "data_profile": dict(profile),
            "requested_components": list(components),
            "build_specification": dict(build or {}),
            "analysis_candidates": [dict(item) for item in analyses],
            "unit_summaries": self._summaries(),
            "skill_directory": self.skill_directory,
        }

    def run(
        self,
        user_request: str,
        *,
        input_artifacts: Iterable[ArtifactRef] = (),
        data_profile: Mapping[str, Any] | None = None,
        mode: str = "adaptive",
        run_id: str | None = None,
    ) -> AgentRunResult[ThinkerDirectResponse]:
        if not user_request.strip():
            raise ValueError("user_request must not be empty")
        if self.model is None:
            raise ValueError("ComposerAgent requires a planning model")
        started = time.monotonic()
        run_id = run_id or f"run-{uuid.uuid4().hex[:12]}"
        artifacts = tuple(input_artifacts)
        profile = dict(data_profile or {})
        steps: list[AgentStep] = []
        trace: list[dict[str, Any]] = []
        model_calls = 0
        build: dict[str, Any] = {}
        candidates: dict[str, list[dict[str, Any]]] = {key: [] for key in ("space", "time", "experiment")}
        unit_selections: dict[str, dict[str, Any]] = {}
        axis_status: dict[str, str] = {}
        discarded_candidates: dict[str, list[dict[str, str]]] = {}
        counts: dict[str, dict[str, int]] = {}
        selected: list[dict[str, Any]] = []
        judge: dict[str, Any] = {}
        errors: list[str] = []

        def ask(stage: str, prompt: str, context: Mapping[str, Any]) -> str:
            nonlocal model_calls
            if model_calls >= self.thinking_budget.max_steps:
                raise RuntimeError("Composer model-call budget exhausted")
            if self.thinking_budget.timeout_seconds is not None:
                remaining = self.thinking_budget.timeout_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    raise TimeoutError("Composer planning deadline reached")
            messages, original, size = self._fit_messages(
                stage, prompt, {"run_id": run_id, "stage": stage, **context},
                self.thinking_budget.max_context_chars,
            )
            item = {"stage": stage, "request": messages, "original_chars": original,
                    "input_chars": size, "compressed": size < original}
            trace.append(item)
            model_calls += 1
            reply = self.model.generate(
                messages,
                timeout_seconds=(
                    None if self.thinking_budget.timeout_seconds is None else
                    max(0.001, self.thinking_budget.timeout_seconds - (time.monotonic() - started))
                ),
            )
            raw = str(getattr(reply, "content", reply)).strip()
            item["response"] = raw
            return raw

        def record(stage: str, observation: Mapping[str, Any], error: str = "") -> None:
            steps.append(AgentStep(
                len(steps) + 1, stage, {}, dict(observation), error, (), started, time.monotonic()
            ))

        try:
            if mode == "adaptive":
                router = _decision(ask("composer.route", ROUTER_PROMPT, self._context(request=user_request, artifacts=artifacts, profile=profile, components=[])), "components", (*self.VALID_COMPONENTS, "all", "analysis"))
                routed = router.get("components") or []
                components = self._normalize_components([routed] if isinstance(routed, str) else routed)
                if not components:
                    raise _IncompletePlan("incomplete", "The router selected no recognized component.")
                route_reason = str(router.get("reason", ""))
                uncertainties = list(router.get("uncertainties", [])) if isinstance(router.get("uncertainties", []), list) else []
            else:
                components = self._manual_components(mode)
                route_reason = f"manual composer selection: {mode}"
                uncertainties = []
            record("composer.route", {"mode": mode, "selected_components": components, "reason": route_reason})

            if "build" in components:
                raw = ask("composer.build", BUILD_PROMPT, self._context(request=user_request, artifacts=artifacts, profile=profile, components=components))
                build = self._intermediate(raw, "description")
                if not raw or not build:
                    raise _IncompletePlan("incomplete", "Build returned no specification.")
                build["composer"] = "build"
                record("composer.build", {"readiness": build.get("readiness", "unknown"), "preparation_count": len(build.get("preparation_plan") or [])})

            def run_axis(axis: str, select_prompt: str, prompt: str) -> None:
                counts[axis] = {"min": AXIS_MIN, "max": AXIS_MAX, "actual": 0}
                upstream = candidates["space"] + candidates["time"] if axis == "experiment" else []
                context = self._context(
                    request=user_request, artifacts=artifacts, profile=profile,
                    components=components, build=build,
                    analyses=upstream,
                )
                context["axis"] = axis
                stage = "composer.experiment" if axis == "experiment" else f"composer.analysis.{axis}"
                selection_stage = f"{stage}.unit_select"
                selection_raw = ask(selection_stage, select_prompt, context)
                selection = self._selection(self._intermediate(selection_raw, "selected_units"))
                unit_selections[axis] = selection
                ids = selection["selected_unit_ids"]
                record(selection_stage, {"selected_unit_ids": ids, "support_status": selection["support_status"]})
                if selection["support_status"] == "unsupported" or not ids:
                    axis_status[axis] = "unsupported" if selection["support_status"] == "unsupported" else "no_units"
                    return
                analysis_ids = {
                    unit_id for unit_id in ids
                    if self.units.cards[unit_id].get("class") == "analysis"
                }
                if not analysis_ids:
                    axis_status[axis] = "no_analysis_units"
                    record(stage, {"candidate_count": 0, "reason": axis_status[axis]})
                    return
                generation_context = dict(context)
                generation_context.pop("unit_summaries")
                generation_context["unit_selection"] = selection
                generation_context["candidate_target"] = {"min": AXIS_MIN, "max": AXIS_MAX}
                generation_context["selected_unit_cards"] = list(self.units.read(ids).values())
                raw = ask(stage, prompt, generation_context)
                data = self._intermediate(raw, "candidates")
                values = data.get("candidates") or data.get("analysis_candidates") or data.get("plans")
                if not values and ("analysis" in data or "plan_text" in data):
                    values = [data]
                if isinstance(values, str):
                    values = [v for v in re.split(r"(?m)(?=^(?:#{1,4} |[0-9]+[.)] ))", values) if v.strip()]
                elif isinstance(values, Mapping):
                    values = [values] if "analysis" in values else list(values.values())
                if not isinstance(values, list):
                    values = []
                valid: list[dict[str, Any]] = []
                seen_chains: set[str] = set()
                discarded_candidates[axis] = []
                for item in values:
                    try:
                        if isinstance(item, str):
                            item = {"analysis": item}
                        if not isinstance(item, Mapping):
                            raise ValueError("Candidate must be an object")
                        candidate = self._candidate_references(item, set(ids), analysis_ids)
                        chain = " ".join(candidate["analysis"].casefold().split())
                        if chain in seen_chains:
                            raise ValueError("Duplicate analysis text")
                        if len(valid) >= AXIS_MAX:
                            raise ValueError(f"Component limit of {AXIS_MAX} reached")
                        seen_chains.add(chain)
                    except ValueError as exc:
                        discarded_candidates[axis].append({
                            "candidate_id": str(item.get("candidate_id", "")) if isinstance(item, Mapping) else "",
                            "reason": str(exc),
                        })
                        continue
                    identifier = str(item.get("candidate_id") or item.get("id") or "").strip()
                    existing = {c["candidate_id"] for group in candidates.values() for c in group}
                    existing.update(c["candidate_id"] for c in valid)
                    number = len(valid) + 1
                    while not identifier or identifier in existing:
                        identifier = f"{axis}-{number:02d}"
                        number += 1
                    candidate["candidate_id"] = identifier
                    candidate["axis"] = axis
                    valid.append(candidate)
                candidates[axis] = valid
                counts[axis]["actual"] = len(valid)
                axis_status[axis] = "completed" if valid else "no_candidates"
                record(stage, {"candidate_count": len(valid), "discarded_candidates": discarded_candidates[axis]})

            if "space" in components:
                run_axis("space", SPACE_SELECT_PROMPT, SPACE_PROMPT)
            if "time" in components:
                run_axis("time", TIME_SELECT_PROMPT, TIME_PROMPT)

            if "experiment" in components:
                run_axis("experiment", EXPERIMENT_SELECT_PROMPT, EXPERIMENT_PROMPT)

            all_candidates = [item for axis in ("space", "time", "experiment") for item in candidates[axis]]
            known = {item["candidate_id"]: item for item in all_candidates}
            if components != ["build"] and not all_candidates:
                if build.get("readiness") == "insufficient":
                    raise _IncompletePlan("needs_information", "Build found insufficient inputs for the requested analysis.")
                raise _IncompletePlan("incomplete", "The requested analysis produced no usable candidate.")
            if all_candidates:
                if len(known) != len(all_candidates):
                    raise _IncompletePlan("incomplete", "Candidate IDs must be unique across composers.")
                judge = _decision(ask("composer.synthesis", JUDGE_PROMPT, {
                    "user_request": user_request,
                    "data_profile": profile,
                    "build_specification": build,
                    "candidate_plans": all_candidates,
                    "selection_target": {"min": PLAN_MIN, "max": PLAN_MAX, "available": len(known)},
                    "requested_components": components,
                    "unit_selections": unit_selections,
                }), "selected_candidates", known)
                selected_ids = set()
                for item in judge["selected_candidates"]:
                    if isinstance(item, str):
                        item = {"candidate_id": item}
                    if isinstance(item, Mapping):
                        identifier = str(item.get("candidate_id") or item.get("id") or "").strip()
                        if identifier in known and identifier not in selected_ids:
                            selected.append({**item, "candidate_id": identifier})
                            selected_ids.add(identifier)
                # Respect explicit ranks, falling back to the response order.
                def rank(item: Mapping[str, Any]) -> int:
                    value = str(item.get("rank", "")).strip()
                    return int(value) if value.isdecimal() and len(value) < 10 else len(known) + 1

                selected.sort(key=rank)
                if len(selected) > PLAN_MAX:
                    judge["over_limit_ids"] = [c["candidate_id"] for c in selected[PLAN_MAX:]]
                    selected = selected[:PLAN_MAX]
                counts["plan"] = {"min": PLAN_MIN, "max": PLAN_MAX, "actual": len(selected)}
                judge["selected_candidates"] = selected
                record("composer.synthesis", {"candidate_count": len(all_candidates), "selected_count": len(selected)})
                if not selected:
                    raise _IncompletePlan("no_supported_analysis", "The judge selected no recognized analysis candidate.")

            selected_candidates = [known[str(item["candidate_id"])] for item in selected]
            report_context = {
                "user_request": user_request,
                "data_profile": profile,
                "build_specification": build,
                "selected_candidates": selected_candidates,
                "candidate_counts": counts,
                "judge": judge,
                "requested_components": components,
                "route_reason": route_reason,
                "uncertainties": uncertainties,
                "unit_selections": unit_selections,
                "axis_status": axis_status,
            }
            report = ask("composer.report", REPORT_PROMPT, report_context)
            record("composer.report", {"characters": len(report)})
            if not report:
                raise _IncompletePlan("incomplete", "The planning report was empty.")
            if selected_candidates:
                shortfalls = [f"{name} {count['actual']}/{count['min']}"
                              for name, count in counts.items() if count["actual"] < count["min"]]
                if shortfalls:
                    report = report.rstrip() + "\n\nBelow target (actual/minimum) — " + ", ".join(shortfalls)
                lines = ["## Candidate Unit references", ""]
                for candidate in selected_candidates:
                    citations = ", ".join(f"`{uid}`" for uid in candidate["unit_ids"])
                    lines.append(f"- `{candidate['candidate_id']}` | {citations}")
                report = report.rstrip() + "\n\n" + "\n".join(lines)
            metadata = {
                "plan_mode": "modular",
                "composer_mode": mode,
                "run_id": run_id,
                "user_request": user_request,
                "input_artifacts": [asdict(item) for item in artifacts],
                "data_profile": profile,
                "selected_composers": components,
                "model_calls": model_calls,
                "tool_calls": 0,
                "build_specification": build,
                "analysis_candidates": candidates,
                "candidate_counts": counts,
                "unit_selections": unit_selections,
                "axis_status": axis_status,
                "discarded_candidates": discarded_candidates,
                "judge_result": judge,
                "report_text": report,
                "report_status": "completed",
                "route_reason": route_reason,
                "uncertainties": uncertainties,
                "stage_trace": trace,
                "work_unchanged": True,
            }
            return AgentRunResult(
                output=ThinkerDirectResponse(report, "method_advice"), success=True,
                status="completed", termination_reason="no_execution",
                termination_detail="Modular Composer plan completed; Work was not started.",
                steps=tuple(steps), elapsed_seconds=time.monotonic() - started,
                metadata=metadata,
            )
        except Exception as exc:
            incomplete = isinstance(exc, _IncompletePlan)
            errors.append(str(exc) if incomplete else f"{type(exc).__name__}: {exc}")
            record("composer.error", {"model_calls": model_calls}, errors[-1])
            fallback = json.dumps({"build": build, "candidates": candidates, "judge": judge}, ensure_ascii=False, indent=2)
            metadata = {
                "plan_mode": "modular", "composer_mode": mode,
                "run_id": run_id,
                "user_request": user_request,
                "input_artifacts": [asdict(item) for item in artifacts],
                "data_profile": profile,
                "selected_composers": locals().get("components", []),
                "model_calls": model_calls, "tool_calls": 0,
                "build_specification": build, "analysis_candidates": candidates,
                "candidate_counts": counts,
                "unit_selections": unit_selections,
                "axis_status": axis_status,
                "discarded_candidates": discarded_candidates,
                "judge_result": judge, "report_text": fallback,
                "report_status": "skipped" if incomplete else "failed", "errors": errors,
                "stage_trace": trace, "work_unchanged": True,
            }
            return AgentRunResult(
                output=ThinkerDirectResponse(fallback, "planning_incomplete"), success=False,
                status=exc.reason if incomplete else "failed",
                termination_reason=exc.reason if incomplete else "planning_failed",
                termination_detail=errors[-1], steps=tuple(steps),
                elapsed_seconds=time.monotonic() - started, metadata=metadata,
            )

