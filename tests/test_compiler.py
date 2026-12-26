import json
from pathlib import Path

from spacomposer.compiler import ModularPlanCompiler
from spacomposer.contracts import ArtifactRef
from spacomposer.handoff import bind_plan


def modular_result():
    return {
        "success": True,
        "metadata": {
            "plan_mode": "modular",
            "run_id": "run-test",
            "user_request": "Study a tissue.",
            "input_artifacts": [{"artifact_id": "input", "uri": "tissue.h5ad"}],
            "selected_composers": ["build", "space"],
            "build_specification": {
                "composer": "build",
                "readiness": "conditional",
                "preparation_plan": [{"unit_ids": ["data_profile"]}],
                "uncertainty": ["replicates need confirmation"],
            },
            "analysis_candidates": {
                "space": [{
                    "candidate_id": "space-01",
                    "axis": "space",
                    "question": "Where are domains?",
                    "analysis": "Identify domains.",
                    "purpose": "Map tissue structure.",
                    "unit_ids": ["spatial_domain_identification"],
                    "skill_ids": ["banksy_spatial_domains"],
                    "limitations": ["One section."],
                }],
                "time": [],
                "experiment": [],
            },
            "judge_result": {
                "selected_candidates": [{"candidate_id": "space-01", "rank": 1}]
            },
        },
    }


def test_modular_result_compiles_to_valid_scientific_plan():
    payload = modular_result()
    payload["metadata"]["analysis_candidates"]["space"][0]["unit_references"] = [
        {"unit_id": "spatial_domain_identification", "reason": "Defines the domain-level evidence."}
    ]
    plan = ModularPlanCompiler().compile(
        payload,
        input_artifacts=(ArtifactRef("input", "tissue.h5ad"),),
    )
    assert [order.order_id for order in plan.work_orders] == ["build-prepare", "space-01"]
    assert plan.work_orders[1].dependencies == ("build-prepare",)
    assert "banksy_spatial_domains" in plan.work_orders[1].skill_ids
    assert '"unit_references"' in plan.work_orders[1].objective
    assert "Defines the domain-level evidence." in plan.work_orders[1].objective


def test_handoff_accepts_modular_result_without_manual_binding():
    plan = bind_plan(modular_result())
    assert len(plan.work_orders) == 2
    assert plan.work_orders[0].task_kind == "build_preparation"


def test_compiled_work_keeps_context_and_requires_computed_findings(tmp_path):
    from spacomposer.act_validation import validate_outputs
    from spacomposer.contracts import ScientificPlan

    payload = modular_result()
    payload["metadata"]["data_profile"] = {"donors": 6}
    plan = ScientificPlan.from_dict(bind_plan(payload).to_dict())
    assert plan.research_context["original_request"] == "Study a tissue."
    assert plan.research_context["data_profile"] == {"donors": 6}
    for order in plan.work_orders:
        (tmp_path / order.expected_outputs[0].path).write_text('{"n":6}', encoding="utf-8")
        note = tmp_path / "findings.md"
        note.write_text(" ", encoding="utf-8")
        assert validate_outputs(order, tmp_path)[2]
        note.write_text("Six donors.", encoding="utf-8")
        outputs, _, errors = validate_outputs(order, tmp_path)
        assert not errors
        assert "findings" in {item.artifact_id for item in outputs}
