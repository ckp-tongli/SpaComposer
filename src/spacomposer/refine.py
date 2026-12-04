"""Free-form research-seed refinement for SpaComposer.

ReFine is deliberately separate from :mod:`spacomposer.thinker`.  It accepts a
natural-language research seed and optional prose context, retrieves a small
set of relevant local Unit and Skill references, and asks one planning model to
turn the seed into a testable analysis chain.  It never executes tools and it
does not require a prior ``ScientificPlan`` or a rigid input schema.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence

from .skills import SkillSpec, load_skills
from .thinker import UnitCatalog


class RefinementModel(Protocol):
    """Small model interface shared with the existing OpenAI-compatible client."""

    def generate(self, messages: Sequence[object], **kwargs: object) -> object: ...


@dataclass(frozen=True)
class RefineInput:
    """Loose natural-language inputs accepted by ReFine.

    Only ``seed`` is required.  The other fields intentionally remain prose so
    callers may pass a paragraph, a pasted plan, reviewer feedback, or nothing.
    """

    seed: str
    context: str = ""
    data_notes: str = ""
    focus: str = ""
    constraints: str = ""


@dataclass(frozen=True)
class RetrievedResources:
    """Auditable, compact retrieval result supplied to the model."""

    analysis_units: tuple[dict[str, Any], ...] = ()
    unit_cards: tuple[dict[str, Any], ...] = ()
    skills: tuple[dict[str, Any], ...] = ()
    skill_guidance: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "analysis_units": list(self.analysis_units),
            "unit_cards": list(self.unit_cards),
            "skills": list(self.skills),
            "skill_guidance": list(self.skill_guidance),
        }


@dataclass(frozen=True)
class RefineResult:
    """Stable result envelope for a free-form refinement run."""

    payload: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return dict(self.payload)


REFINE_SYSTEM_PROMPT = """You are SpaComposer ReFine, a scientific planning assistant.
You receive a natural-language research seed and optional prose context. The
seed may be incomplete, informal, or copied from an existing plan. Infer the
scientific objective and important gaps without pretending that missing data
exist. Do not execute tools, invent observed results, or claim that analyses
have run.

Use the supplied Analysis Unit and Skill references as optional scientific and
procedural guidance. They are not a rigid workflow and do not need to be used
when they do not fit. Prefer one coherent primary analysis chain over a catalog
of unrelated methods. Make dependencies meaningful: state what each step
consumes and what evidence it contributes to the next step.

The requested output fields below are a helpful reporting structure, not a
requirement to force every seed into the same shape. Omit, simplify, or mark a
field uncertain when the input does not support it. Distinguish observed data,
inferred quantities, association, and causation; distinguish real time from
pseudotime and spatial proximity from communication.
"""

REFINE_USER_GUIDE = """Develop a refined research plan from the seed. First infer the
scientific object, objective, central hypothesis, and the most consequential
unknowns. Then propose a minimal decisive analysis chain and, if useful, a few
optional extensions. Include alternative explanations, validation or
falsification checks, and statistical/data constraints that materially affect
interpretation. State uncertainty and unresolved information rather than
silently filling it in.

Make the primary chain computationally concrete. For each substantive step,
name a suitable tool or package and explain its role, then give a short,
ordered calculation procedure from the stated inputs to the output used by
the next step. Helpful details include the data representation or count layer,
filtering or aggregation, the quantity being calculated, a statistical model
or contrast where relevant, and the resulting scores, labels, or tables.
For statistical steps, explain the sampling or aggregation unit, outcome,
predictor, comparison, and uncertainty estimate rather than only naming a test.
Prefer one practical implementation per step; offer alternatives when data
conditions materially change the choice. Explain consequential parameter
choices or example defaults, leaving unresolved settings conditional on the
data. Name identifiable software packages rather than broad toolset categories
or placeholders such as 'reference_mapping_tool'. When an exact callable is
uncertain, name the package, describe the operation, and flag its API for checking.
Use callable names only when supported by the references or known with confidence.
Distinguish a suggested external package from a tool documented in the supplied
references, and do not assume that either is installed or has been executed.
Keep the original scientific quantity and inference limits when adding detail:
spatial coherence alone does not identify temporal persistence or causation.
These details can be concise prose or structured substeps; adapt their depth
to the research seed rather than imposing a fixed recipe.

Return a JSON object when possible with these suggested keys:
scientific_object, objective, gaps, refined_hypothesis, analysis_chain,
required_data, statistical_constraints, alternative_explanations,
validation_plan, minimal_plan, optional_extensions, assumptions,
unresolved_items, uncertainty. Each analysis_chain item may contain step_id,
depends_on, analysis_unit_ids, skill_ids, inputs, method, tools,
calculation_steps, estimand,
expected_output, acceptance_check, and limitations. Natural-language content
is preferred inside these fields. If a structured response is not appropriate,
return a clear Markdown plan; the caller will preserve it as free text.

Do not force an analysis unit or skill merely because it appears in the
reference list. Do not output execution code or a Worker handoff.
"""


_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_–-]{2,}|[\u4e00-\u9fff]{2,}")
_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "using",
    "whether", "what", "which", "where", "when", "then", "than", "have",
    "will", "can", "could", "should", "analysis", "data", "研究", "分析",
    "数据", "问题", "希望", "进行", "以及", "通过", "如何",
}


def _tokens(text: str) -> set[str]:
    return {
        token.lower()
        for token in _TOKEN_RE.findall(text or "")
        if token.lower() not in _STOPWORDS
    }


def _clip(value: object, limit: int) -> str:
    text = str(value or "")
    return text if len(text) <= limit else text[: max(0, limit - 3)] + "..."


def _resource_text(value: object) -> str:
    if isinstance(value, Mapping):
        return " ".join(f"{key} {_resource_text(item)}" for key, item in value.items())
    if isinstance(value, (list, tuple, set)):
        return " ".join(_resource_text(item) for item in value)
    return str(value or "")


def _score(query: set[str], text: str, identifier: str = "") -> float:
    words = _tokens(text)
    if not query or not words:
        return 0.0
    overlap = len(query & words)
    id_overlap = len(query & _tokens(identifier))
    # Identifier matches are useful but should not overwhelm scientific purpose.
    return float(overlap) + 0.5 * float(id_overlap)


class RefineResourceRetriever:
    """Retrieve relevant Unit and Skill snippets without changing either catalog."""

    def __init__(
        self,
        *,
        units_path: str | Path | None = None,
        skills_dir: str | Path | None = None,
        max_units: int = 7,
        max_unit_cards: int = 4,
        max_skills: int = 6,
        max_skill_guidance: int = 3,
    ) -> None:
        self.units = UnitCatalog(units_path)
        self.skills: dict[str, SkillSpec] = load_skills(skills_dir)
        self.max_units = max(1, max_units)
        self.max_unit_cards = max(1, min(max_unit_cards, self.max_units))
        self.max_skills = max(1, max_skills)
        self.max_skill_guidance = max(1, min(max_skill_guidance, self.max_skills))

    def retrieve(self, request: RefineInput) -> RetrievedResources:
        query = _tokens(" ".join([
            request.seed, request.context, request.data_notes,
            request.focus, request.constraints,
        ]))
        unit_rows: list[tuple[float, dict[str, Any]]] = []
        for card in self.units.cards.values():
            text = _resource_text({
                "id": card.get("id"),
                "class": card.get("class"),
                "purpose": card.get("purpose"),
                "inputs": card.get("inputs"),
                "outputs": card.get("outputs"),
                "limits": card.get("limits"),
            })
            unit_rows.append((_score(query, text, str(card.get("id", ""))), card))
        unit_rows.sort(key=lambda item: (-item[0], str(item[1].get("id", ""))))
        chosen_units = [card for _, card in unit_rows[: self.max_units]]
        unit_summaries = [
            {
                "id": card.get("id"),
                "class": card.get("class"),
                "purpose": _clip(card.get("purpose"), 500),
                "inputs": card.get("inputs", {}),
                "outputs": card.get("outputs", {}),
            }
            for card in chosen_units
        ]
        unit_cards = tuple(
            json.loads(_clip(json.dumps(card, ensure_ascii=False), 2600))
            if len(json.dumps(card, ensure_ascii=False)) <= 2600
            else {
                "id": card.get("id"),
                "class": card.get("class"),
                "purpose": card.get("purpose", ""),
                "inputs": card.get("inputs", {}),
                "outputs": card.get("outputs", {}),
                "preconditions": card.get("preconditions", []),
                "limits": card.get("limits", []),
            }
            for card in chosen_units[: self.max_unit_cards]
        )

        skill_rows: list[tuple[float, SkillSpec]] = []
        for spec in self.skills.values():
            text = " ".join([spec.name, spec.description, spec.when_to_use, spec.body[:1800]])
            skill_rows.append((_score(query, text, spec.name), spec))
        skill_rows.sort(key=lambda item: (-item[0], item[1].name))
        chosen_skills = [spec for _, spec in skill_rows[: self.max_skills]]
        skill_summaries = tuple({
            "skill_id": spec.name,
            "description": _clip(spec.description, 420),
            "when_to_use": _clip(spec.when_to_use, 420),
            "requires_toolsets": list(spec.requires_toolsets),
        } for spec in chosen_skills)
        guidance = tuple({
            "skill_id": spec.name,
            "description": spec.description,
            "when_to_use": spec.when_to_use,
            "guidance": _clip(spec.body, 1800),
        } for spec in chosen_skills[: self.max_skill_guidance])
        return RetrievedResources(
            analysis_units=tuple(unit_summaries),
            unit_cards=unit_cards,
            skills=skill_summaries,
            skill_guidance=guidance,
        )


def _extract_json(text: str) -> tuple[dict[str, Any] | None, str]:
    """Parse a model JSON envelope while preserving Markdown fallbacks."""
    raw = str(text or "").strip()
    candidates = [raw]
    fenced = re.search(r"```(?:json)?\s*(.*?)```", raw, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        candidates.insert(0, fenced.group(1).strip())
    first, last = raw.find("{"), raw.rfind("}")
    if first >= 0 and last > first:
        candidates.append(raw[first:last + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (TypeError, json.JSONDecodeError):
            continue
        if isinstance(parsed, dict):
            return parsed, "json"
    return None, "text"


def _as_list(value: object) -> list[Any]:
    if isinstance(value, list):
        return value
    if value in (None, ""):
        return []
    return [value]


def _pick(data: Mapping[str, Any], *keys: str, default: object = "") -> object:
    for key in keys:
        value = data.get(key)
        if value not in (None, "", []):
            return value
    return default


class RefineAgent:
    """One-call, free-form seed refiner with deterministic local retrieval."""

    def __init__(
        self,
        model: RefinementModel,
        *,
        retriever: RefineResourceRetriever | None = None,
        timeout_seconds: float | None = 1000.0,
        max_context_chars: int = 100_000,
    ) -> None:
        self.model = model
        self.retriever = retriever or RefineResourceRetriever()
        self.timeout_seconds = timeout_seconds
        self.max_context_chars = max_context_chars

    def run(
        self,
        seed: str,
        *,
        context: str = "",
        data_notes: str = "",
        focus: str = "",
        constraints: str = "",
        run_id: str | None = None,
    ) -> RefineResult:
        request = RefineInput(
            seed=str(seed or "").strip(),
            context=str(context or "").strip(),
            data_notes=str(data_notes or "").strip(),
            focus=str(focus or "").strip(),
            constraints=str(constraints or "").strip(),
        )
        if not request.seed:
            raise ValueError("ReFine requires a non-empty natural-language seed")
        started = time.monotonic()
        resources = self.retriever.retrieve(request)
        model_context = {
            "research_seed": request.seed,
            "optional_context": request.context,
            "data_notes": request.data_notes,
            "requested_focus": request.focus,
            "constraints": request.constraints,
            "retrieved_references": resources.to_dict(),
        }
        user_content = json.dumps(model_context, ensure_ascii=False, indent=2)
        if len(user_content) > self.max_context_chars:
            raise ValueError("ReFine context character budget exceeded")
        reply = self.model.generate(
            [
                {"role": "system", "content": REFINE_SYSTEM_PROMPT + "\n\n" + REFINE_USER_GUIDE},
                {"role": "user", "content": user_content},
            ],
            timeout_seconds=self.timeout_seconds,
        )
        raw = str(getattr(reply, "content", reply)).strip()
        parsed, parse_mode = _extract_json(raw)
        if parsed is None:
            parsed = {
                "scientific_object": "",
                "objective": "",
                "gaps": [],
                "refined_hypothesis": "",
                "analysis_chain": [],
                "required_data": [],
                "statistical_constraints": [],
                "alternative_explanations": [],
                "validation_plan": [],
                "minimal_plan": [],
                "optional_extensions": [],
                "assumptions": [],
                "unresolved_items": [],
                "uncertainty": "The model returned unstructured text; manual review is required.",
                "refined_plan_text": raw,
            }
        payload = {
            "schema_version": "spacomposer/refined-plan/0.1",
            "run_id": run_id or f"refine-{uuid.uuid4().hex[:12]}",
            "input_provenance": {
                "type": "free_text_seed",
                "source_plan_id": None,
                "has_optional_context": bool(request.context),
                "has_data_notes": bool(request.data_notes),
            },
            "seed": request.seed,
            "scientific_object": _pick(parsed, "scientific_object", "analysis_object"),
            "objective": _pick(parsed, "objective", "scientific_question", "research_objective"),
            "gaps": _as_list(_pick(parsed, "gaps", "missing_information", default=[])),
            "refined_hypothesis": _pick(parsed, "refined_hypothesis", "hypothesis", default=""),
            "analysis_chain": _as_list(_pick(parsed, "analysis_chain", "primary_analysis_chain", default=[])),
            "required_data": _as_list(_pick(parsed, "required_data", "data_requirements", default=[])),
            "statistical_constraints": _as_list(_pick(parsed, "statistical_constraints", "statistics", default=[])),
            "alternative_explanations": _as_list(_pick(parsed, "alternative_explanations", "competing_explanations", default=[])),
            "validation_plan": _as_list(_pick(parsed, "validation_plan", "validation", default=[])),
            "minimal_plan": _as_list(_pick(parsed, "minimal_plan", "minimal_decisive_plan", default=[])),
            "optional_extensions": _as_list(_pick(parsed, "optional_extensions", "extensions", default=[])),
            "assumptions": _as_list(_pick(parsed, "assumptions", default=[])),
            "unresolved_items": _as_list(_pick(parsed, "unresolved_items", "open_items", default=[])),
            "uncertainty": _pick(parsed, "uncertainty", "confidence", default="Not fully specified by the seed."),
            "resource_retrieval": resources.to_dict(),
            "trace": {
                "model_calls": 1,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "parse_mode": parse_mode,
                "model": getattr(self.model, "model", None),
            },
        }
        if parse_mode == "text":
            payload["raw_response"] = raw
        else:
            payload["raw_response"] = raw
        # Preserve any model-specific fields without allowing them to replace the
        # stable envelope above.
        for key, value in parsed.items():
            payload.setdefault(key, value)
        return RefineResult(payload)

