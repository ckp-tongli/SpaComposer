"""Compile modular Composer results into the existing execution contract.

The Composer layer describes scientific plans in a human-readable form. This
module turns a completed modular result into ``ScientificPlan`` and
``WorkOrder`` objects consumed by the existing OpenHands adapter. It has no
execution code and does not change the Worker protocol.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable, Mapping

from .composers import has_analysis_content
from .contracts import (
    AcceptanceCheck,
    ArtifactRef,
    ExecutionBudget,
    ExpectedOutput,
    FINDINGS_OUTPUT,
    ScientificPlan,
    WorkOrder,
)
from .skills import load_skills
from .thinker import UnitCatalog
from .validator import ContractValidator


_ID_RE = re.compile(r"[^A-Za-z0-9._:-]+")

# Unit-to-Skill defaults are deliberately conservative. Candidate-provided
# registered Skill IDs take priority. These mappings only fill the execution
# guidance required by WorkOrder when a model returns Unit IDs alone.
_UNIT_SKILLS: dict[str, tuple[str, ...]] = {
    "data_profile": ("scrna_basic",),
    "expression_qc_normalization": ("scrna_basic",),
    "expression_representation": ("scrna_basic",),
    "batch_graph_integration": ("integration_annotation",),
    "multimodal_latent_preparation": ("multivi_rna_atac",),
    "spatial_graph_preparation": ("spatial_basic",),
    "spatial_section_registration": ("spateo_slice_reconstruction",),
    "velocity_input_preparation": ("rna_velocity",),
    "reference_query_preparation": ("reference_label_transfer",),
    "communication_context_preparation": ("cell_communication",),
    "temporal_covariate_preparation": ("temporal_dynamics",),
    "scatac_preparation": ("scatac_qc_preprocess",),
    "virtual_tissue_construction": ("sccube_spatial_simulation",),
    "spatial_domain_identification": ("banksy_spatial_domains",),
    "spatial_feature_pattern": ("spatial_autocorrelation",),
    "spatial_neighborhood_relations": ("spatial_point_patterns",),
    "niche_identification": ("spatial_basic",),
    "spatial_axis_definition": ("spatial_basic",),
    "gene_program_discovery": ("spatial_gene_modules",),
    "functional_activity_scoring": ("functional_programs",),
    "feature_contrast": ("condition_comparison",),
    "composition_comparison": ("compositional_abundance",),
    "functional_enrichment": ("functional_programs",),
    "cell_cell_communication": ("cell_communication",),
    "communication_program_discovery": ("cell_communication",),
    "regulatory_network_inference": ("regulatory_networks",),
    "progression_inference": ("cellrank_pseudotime_kernel",),
    "rna_velocity_inference": ("rna_velocity",),
    "temporal_transport": ("moscot_spatiotemporal_trajectories",),
    "fate_mapping": ("cellrank_fate_analysis",),
    "axis_feature_dynamics": ("temporal_dynamics",),
    "feature_prediction": ("cpa_perturbation_response",),
    "tissue_3d_reconstruction": ("spateo_slice_reconstruction",),
    "morphodynamic_field": ("spateo_morphogenesis",),
    "scatac_representation_clustering": ("scatac_embedding_clustering",),
    "scatac_peak_differential": ("scatac_peak_differential",),
    "scatac_regulatory_interpretation": ("scatac_regulatory_interpretation",),
    "virtual_gene_knockout": ("sctenifoldknk_virtual_knockout",),
    "spatial_perturbation_prediction": ("celcomen_spatial_counterfactual",),
    "cell_fate_perturbation": ("celloracle_tf_state_perturbation",),
    "transcriptional_perturbation_prediction": ("cpa_perturbation_response",),
}

_AXIS_FALLBACKS = {
    "build": ("scrna_basic", "spatial_basic"),
    "space": ("spatial_basic",),
    "time": ("temporal_dynamics",),
    "experiment": ("sctenifoldknk_virtual_knockout",),
}


def _clean_id(value: object, fallback: str) -> str:
    text = _ID_RE.sub("-", str(value or "")).strip("-._:")
    return text[:120] or fallback


def _string_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value if str(item).strip()]
    return []


def _text(value: object, limit: int = 7000) -> str:
    if isinstance(value, str):
        return value[:limit]
    if value is None:
        return ""
    return json.dumps(value, ensure_ascii=False, indent=2)[:limit]


class ModularPlanCompiler:
    """Compile a successful modular Composer result into a validated plan."""

    def __init__(
        self,
        *,
        units_path: str | Path | None = None,
        skills_dir: str | Path | None = None,
    ) -> None:
        self.units = UnitCatalog(units_path)
        self.skills = load_skills(skills_dir)
        self.skill_ids = frozenset(self.skills)

    def _artifacts(
        self,
        metadata: Mapping[str, Any],
        input_artifacts: Iterable[ArtifactRef] | None,
    ) -> tuple[ArtifactRef, ...]:
        source = input_artifacts
        if source is None:
            source = metadata.get("input_artifacts", ())
        # Results created by the first modular prototype kept the input only
        # inside the auditable stage trace. Recover it for compatibility.
        if not source:
            trace = metadata.get("stage_trace", ())
            recovered: list[Mapping[str, Any]] = []
            if isinstance(trace, list):
                for item in trace:
                    if not isinstance(item, Mapping):
                        continue
                    messages = item.get("request", ())
                    if not isinstance(messages, list):
                        continue
                    for message in messages:
                        if not isinstance(message, Mapping) or message.get("role") != "user":
                            continue
                        try:
                            context = json.loads(str(message.get("content", "")))
                        except json.JSONDecodeError:
                            continue
                        values = context.get("input_artifacts")
                        if isinstance(values, list):
                            recovered.extend(value for value in values if isinstance(value, Mapping))
                            break
                    if recovered:
                        break
            source = recovered
        artifacts = tuple(
            item if isinstance(item, ArtifactRef) else ArtifactRef.from_dict(item)
            for item in source
        )
        if not artifacts:
            raise ValueError("A modular plan needs at least one input artifact before execution")
        return artifacts

    def _units_for(self, item: Mapping[str, Any]) -> list[str]:
        values: list[str] = []
        for key in ("unit_ids", "analysis_unit_ids", "known_unit_ids"):
            for value in _string_list(item.get(key)):
                if value in self.units.cards and value not in values:
                    values.append(value)
        return values

    def _skills_for(self, item: Mapping[str, Any], axis: str) -> tuple[str, ...]:
        chosen: list[str] = []
        for value in _string_list(item.get("skill_ids")):
            if value in self.skill_ids and value not in chosen:
                chosen.append(value)
        if chosen:
            return tuple(chosen)
        for unit_id in self._units_for(item):
            for value in _UNIT_SKILLS.get(unit_id, ()):
                if value in self.skill_ids and value not in chosen:
                    chosen.append(value)
        if not chosen:
            chosen = [value for value in _AXIS_FALLBACKS.get(axis, ("scrna_basic",)) if value in self.skill_ids]
        if not chosen:
            raise ValueError(f"No registered Skill can execute {axis!r} candidate")
        return tuple(chosen)

    def _build_skills(self, build: Mapping[str, Any]) -> tuple[str, ...]:
        units: list[str] = []
        for step in build.get("preparation_plan", ()):
            if isinstance(step, Mapping):
                for unit_id in _string_list(step.get("unit_ids")):
                    if unit_id in self.units.cards and unit_id not in units:
                        units.append(unit_id)
        # Keep Build preparation guidance focused on data inspection. The
        # Composer may mention conditional downstream materials, but those
        # should not make the preparation WorkOrder load unrelated analysis
        # Skills.
        chosen: list[str] = []
        for unit_id in units:
            for skill_id in _UNIT_SKILLS.get(unit_id, ()):
                if skill_id in self.skill_ids and skill_id not in chosen:
                    chosen.append(skill_id)
        if not chosen:
            chosen = [item for item in _AXIS_FALLBACKS["build"] if item in self.skill_ids]
        if not chosen:
            raise ValueError("No registered Skill can execute Build preparation")
        return tuple(chosen)

    def _order_objective(
        self,
        candidate: Mapping[str, Any],
        *,
        axis: str,
        build: Mapping[str, Any],
        output_path: str,
    ) -> str:
        fields = {
            "candidate_id": candidate.get("candidate_id"),
            "axis": axis,
            "question": candidate.get("question"),
            "analysis": candidate.get("analysis"),
            "purpose": candidate.get("purpose"),
            "unit_ids": candidate.get("unit_ids"),
            "unit_references": candidate.get("unit_references"),
            "inputs": candidate.get("inputs"),
            "calculation": candidate.get("calculation"),
            "estimand": candidate.get("estimand"),
            "intervention": candidate.get("intervention"),
            "control_design": candidate.get("control_design"),
            "response_variables": candidate.get("response_variables"),
            "validation": candidate.get("validation"),
            "limitations": candidate.get("limitations"),
            "model_measurement_boundary": candidate.get("model_measurement_boundary"),
            "build_readiness": build.get("readiness"),
            "required_build_materials": build.get("required_materials"),
            "output_contract": output_path,
        }
        return (
            "Execute the selected scientific plan using the supplied input artifacts. "
            "Treat the Build specification and Skills as methodological guidance. "
            "Check required materials before analysis, preserve input files, and "
            "write the declared JSON output. Do not present a model prediction as a "
            "measured result.\n\nPlan specification\n" + _text(fields, 11000)
        )

    def compile(
        self,
        payload: Mapping[str, Any],
        *,
        input_artifacts: Iterable[ArtifactRef] | None = None,
        request: str | None = None,
        selected_candidate_ids: Iterable[str] | None = None,
        budget: ExecutionBudget | None = None,
    ) -> ScientificPlan:
        if not isinstance(payload, Mapping):
            raise ValueError("Composer result must be a JSON object")
        if payload.get("success") is False:
            raise ValueError("Composer did not complete a successful plan")
        metadata = payload.get("metadata", payload)
        if not isinstance(metadata, Mapping) or metadata.get("plan_mode") != "modular":
            raise ValueError("The supplied result is not a modular Composer result")
        metadata = dict(metadata)
        artifacts = self._artifacts(metadata, input_artifacts)
        user_request = str(request or metadata.get("user_request") or "Modular virtual-tissue analysis plan").strip()
        if not user_request:
            raise ValueError("The compiled plan needs a non-empty research request")
        run_seed = str(metadata.get("run_id") or payload.get("run_id") or user_request)
        run_id = "plan-" + hashlib.sha256(run_seed.encode("utf-8")).hexdigest()[:16]
        build = metadata.get("build_specification")
        build = dict(build) if isinstance(build, Mapping) else {}
        all_candidates: dict[str, dict[str, Any]] = {}
        raw_candidates = metadata.get("analysis_candidates", {})
        if isinstance(raw_candidates, Mapping):
            for axis, values in raw_candidates.items():
                if isinstance(values, list):
                    for value in values:
                        if isinstance(value, Mapping) and value.get("candidate_id") and has_analysis_content(value):
                            if str(value["candidate_id"]) in all_candidates:
                                raise ValueError("Duplicate analysis candidate ID in modular result")
                            item = dict(value)
                            item.setdefault("axis", str(axis))
                            all_candidates[str(item["candidate_id"])] = item
        judge = metadata.get("judge_result", {})
        ranked = (judge.get("selected_candidates") or ()) if isinstance(judge, Mapping) else ()
        selected_ids = list(selected_candidate_ids or ())
        if not selected_ids:
            selected_ids = [
                str(item.get("candidate_id")) for item in ranked
                if isinstance(item, Mapping) and str(item.get("candidate_id")) in all_candidates
            ]
        build_only = metadata.get("selected_composers") in (["build"], ("build",)) or (
            not metadata.get("selected_composers") and metadata.get("composer_mode") == "build"
        )
        if not selected_ids and not (build and build_only and not all_candidates):
            raise ValueError("Cannot compile an analysis without a selected candidate. Use Build mode for preparation alone.")
        if any(candidate_id not in all_candidates for candidate_id in selected_ids):
            raise ValueError("Selected candidate ID is missing from the modular result")
        selected_ids = list(dict.fromkeys(selected_ids))

        work_orders: list[WorkOrder] = []
        compile_notes: list[str] = []
        default_budget = budget or ExecutionBudget(timeout_seconds=900, max_retries=1)

        if build:
            build_id = "build-prepare"
            build_output = "build_manifest.json"
            build_units = []
            for step in build.get("preparation_plan", ()):
                if isinstance(step, Mapping):
                    build_units.extend(_string_list(step.get("unit_ids")))
            build_units = list(dict.fromkeys(item for item in build_units if item in self.units.cards))
            build_skills = self._build_skills(build)
            build_objective = (
                "Prepare and validate the reusable tissue representation described by the Build specification. "
                "Inspect the supplied artifact, record confirmed and missing materials, and write "
                f"{build_output}. Do not claim that downstream biological analysis has run.\n\n"
                + _text({
                    "build_specification": build,
                    "preparation_unit_ids": build_units,
                    "output_contract": build_output,
                }, 13000)
            )
            work_orders.append(WorkOrder(
                run_id=run_id,
                order_id=build_id,
                objective=build_objective,
                task_kind="build_preparation",
                input_artifacts=artifacts,
                method_card_ids=(),
                skill_ids=build_skills,
                expected_outputs=(ExpectedOutput(
                    "build_manifest", "json", "Validated Build specification and material inventory", build_output,
                ), FINDINGS_OUTPUT),
                acceptance_checks=(AcceptanceCheck(
                    "build_manifest_exists", "Build manifest is present", "file_exists", "build_manifest",
                ),),
                boundaries=tuple(_string_list(build.get("uncertainty")) + _string_list(build.get("unavailable_materials"))),
                budget=default_budget,
            ))

        order_by_candidate: dict[str, str] = {}
        for index, candidate_id in enumerate(selected_ids, 1):
            candidate = all_candidates[candidate_id]
            axis = str(candidate.get("axis") or "analysis")
            safe_id = _clean_id(candidate_id, f"analysis-{index:02d}")
            order_id = safe_id
            if order_id in {item.order_id for item in work_orders}:
                order_id = f"{safe_id}-{index:02d}"
            order_by_candidate[candidate_id] = order_id
            output_name = f"{safe_id}_summary.json"
            dependencies: list[str] = []
            if build and any(item.order_id == "build-prepare" for item in work_orders):
                dependencies.append("build-prepare")
            for dependency in _string_list(candidate.get("depends_on")):
                resolved = order_by_candidate.get(dependency)
                if resolved and resolved not in dependencies:
                    dependencies.append(resolved)
            known_units = self._units_for(candidate)
            unknown_units = [item for item in _string_list(candidate.get("unit_ids")) if item not in self.units.cards]
            if unknown_units:
                compile_notes.append(f"{candidate_id}: ignored unknown Unit IDs {unknown_units}")
            skills = self._skills_for(candidate, axis)
            boundaries = _string_list(candidate.get("limitations"))
            boundaries.extend(_string_list(candidate.get("uncertainty")))
            if unknown_units:
                boundaries.append("Unknown Unit IDs were retained as textual guidance and not registered for execution.")
            output = ExpectedOutput(
                "analysis_summary", "json", f"Summary and diagnostics for {candidate_id}", output_name,
            )
            check = AcceptanceCheck(
                "analysis_summary_exists", "Analysis summary is present", "file_exists", "analysis_summary",
            )
            work_orders.append(WorkOrder(
                run_id=run_id,
                order_id=order_id,
                objective=self._order_objective(candidate, axis=axis, build=build, output_path=output_name),
                task_kind=f"{axis}_analysis",
                input_artifacts=artifacts,
                method_card_ids=(),
                skill_ids=skills,
                hypothesis=str(candidate.get("purpose") or candidate.get("question") or ""),
                dependencies=tuple(dependencies),
                fixed_parameters={
                    "composer_axis": axis,
                    "candidate_id": candidate_id,
                    "unit_ids": known_units,
                    "estimand": candidate.get("estimand", ""),
                    "selected_candidate": candidate,
                },
                acceptance_checks=(check,),
                expected_outputs=(output, FINDINGS_OUTPUT),
                boundaries=tuple(boundaries),
                budget=default_budget,
            ))

        rationale = json.dumps({
            "source": "modular_composer",
            "selected_composers": metadata.get("selected_composers", []),
            "build_specification": build,
            "selected_candidate_ids": selected_ids,
            "compile_notes": compile_notes,
        }, ensure_ascii=False, indent=2)
        plan = ScientificPlan(
            run_id=run_id,
            user_request=user_request,
            work_orders=tuple(work_orders),
            rationale=rationale,
            research_context={
                "original_request": metadata.get("user_request") or user_request,
                "data_profile": metadata.get("data_profile") or {},
                **(metadata.get("research_context") or {}),
            },
        )
        ContractValidator(skill_ids=self.skill_ids).validate_plan(plan).raise_for_errors()
        return plan


def compile_modular_result(
    payload: Mapping[str, Any],
    *,
    input_artifacts: Iterable[ArtifactRef] | None = None,
    request: str | None = None,
    selected_candidate_ids: Iterable[str] | None = None,
    budget: ExecutionBudget | None = None,
) -> ScientificPlan:
    """Convenience wrapper for compiling a serialized Composer result."""
    return ModularPlanCompiler().compile(
        payload,
        input_artifacts=input_artifacts,
        request=request,
        selected_candidate_ids=selected_candidate_ids,
        budget=budget,
    )
