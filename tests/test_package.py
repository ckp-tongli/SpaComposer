from pathlib import Path

import pytest

from spacomposer.handoff import bind_plan
from spacomposer.skills import load_skills
from spacomposer.thinker import UnitCatalog


def test_public_catalogs_load_without_scientific_dependencies():
    units = UnitCatalog()
    skills = load_skills()
    assert units.cards
    assert skills
    assert all("tools" not in implementation for card in units.cards.values()
               for implementation in card.get("implementations", ()))
    assert Path(units.path).name == "analysis_units.jsonl"


def test_bindings_accept_skills_without_toolsets_and_load_legacy_fields():
    candidate = {"candidate_id": "base-01", "analysis": "Compare neighborhoods"}
    result = {
        "metadata": {
            "judge_result": {"selected_candidates": [candidate]},
            "branches": {"base": {"candidates": [candidate]}},
        },
    }
    bindings = {
        "objective": "Compare neighborhoods",
        "input_artifacts": [{"artifact_id": "section", "uri": "section.h5ad"}],
        "skill_ids": ["spatial_basic"],
    }
    plan = bind_plan(result, candidate_id="base-01", bindings=bindings)
    serialized = plan.to_dict()
    order, = serialized["work_orders"]
    assert order["skill_ids"] == ("spatial_basic",)
    assert "toolset_ids" not in order and "allowed_tools" not in order
    legacy_fields = {"toolset_ids": ["squidpy_spatial"], "allowed_tools": []}
    assert bind_plan(result, candidate_id="base-01", bindings={**bindings, **legacy_fields}) == plan
    order.update(legacy_fields)
    assert bind_plan(serialized) == plan
    order["allowed_tools"] = ["squidpy_build_spatial_graph"]
    with pytest.raises(ValueError, match="Legacy allowed_tools is nonempty"):
        bind_plan(serialized)
