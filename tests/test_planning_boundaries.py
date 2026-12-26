"""Offline regression tests for planning, compilation and file handoff."""

import json
from pathlib import Path

import pytest

from spacomposer import act_cli, cli, report_cli
from spacomposer.compiler import ModularPlanCompiler
from spacomposer.composers import ComposerAgent
from spacomposer.contracts import ArtifactRef
from spacomposer.handoff import bind_plan, resolve_files
from spacomposer.llm import ChatMessage
from spacomposer.work import OpenHandsAdapter, _skill_context


class Model:
    """Canned responses keyed by stage. No provider or execution SDK needed."""

    def __init__(self, overrides=None):
        self.replies = {
            "composer.route": {"components": ["build", "space"]},
            "composer.build": {"readiness": "ready"},
            "composer.analysis.space.unit_select": {"support_status": "supported", "selected_units": [
                {"unit_id": "spatial_domain_identification", "reason": "Describe regions."}]},
            "composer.analysis.time.unit_select": {"support_status": "supported", "selected_units": [
                {"unit_id": "axis_feature_dynamics", "reason": "Describe temporal patterns."}]},
            "composer.experiment.unit_select": {"support_status": "conditional", "selected_units": [
                {"unit_id": "transcriptional_perturbation_prediction", "reason": "Design a conditional intervention."}]},
            "composer.analysis.space": {"candidates": [{"analysis": "Compare regions.",
                "unit_references": [{"unit_id": "spatial_domain_identification", "reason": "Describe regions."}]}]},
            "composer.analysis.time": {"candidates": [{"candidate_id": "time-01", "analysis": "Compare stage-level programs.",
                "unit_references": [{"unit_id": "axis_feature_dynamics", "reason": "Estimate temporal changes."}]}]},
            "composer.experiment": {"candidates": [{"candidate_id": "experiment-01", "analysis": "Compare a conditional perturbation with a matched control.",
                "unit_references": [{"unit_id": "transcriptional_perturbation_prediction", "reason": "Define a model-conditional response."}]}]},
            "composer.synthesis": {"selected_candidates": [{"candidate_id": "space-01"}]},
            "composer.report": "# Planning report",
            **(overrides or {}),
        }
        self.stages = []
        self.contexts = []

    def generate(self, messages, **kwargs):
        stage = json.loads(messages[-1]["content"])["stage"]
        self.stages.append(stage)
        self.contexts.append(json.loads(messages[-1]["content"]))
        reply = self.replies[stage]
        return ChatMessage("assistant", reply if isinstance(reply, str) else json.dumps(reply))


def plan(model, mode="adaptive"):
    return ComposerAgent(model).run(
        "Compare regions.", input_artifacts=(ArtifactRef("sample", "sample.csv"),), mode=mode,
    )


@pytest.mark.parametrize("mode,overrides,reason", [
    ("adaptive", {"composer.route": {"components": []}}, "incomplete"),
    ("space", {"composer.analysis.space": {"candidates": [{"candidate_id": "x", "analysis": " "}]}}, "incomplete"),
    ("time", {"composer.analysis.time": {"candidates": []}}, "incomplete"),
    ("experiment", {"composer.experiment": {"candidates": []}}, "incomplete"),
    ("time", {"composer.build": {"readiness": "insufficient"},
               "composer.analysis.time": {"candidates": []}}, "needs_information"),
    ("space", {"composer.synthesis": {"selected_candidates": []}}, "no_supported_analysis"),
    ("space", {"composer.synthesis": {"selected_candidates": [{"candidate_id": "missing"}]}}, "no_supported_analysis"),
])
def test_unusable_analysis_stops_before_report(mode, overrides, reason):
    model = Model(overrides)
    result = plan(model, mode)
    assert not result.success and result.status == reason
    assert "composer.report" not in model.stages
    assert result.metadata["report_status"] != "completed"
    with pytest.raises(ValueError):
        bind_plan(result.to_dict())


@pytest.mark.parametrize("mode", ["build", "adaptive"])
def test_intentional_build_only_is_valid(mode):
    result = plan(Model({"composer.route": {"components": ["build"]}}), mode)
    assert result.success
    assert [o.order_id for o in bind_plan(result.to_dict()).work_orders] == ["build-prepare"]


def test_mixed_axes_keep_real_candidates_and_reject_old_false_success():
    model = Model()
    result = plan(model, "analysis")
    assert result.success
    assert result.metadata["model_calls"] == 7
    assert model.stages == [
        "composer.build",
        "composer.analysis.space.unit_select", "composer.analysis.space",
        "composer.analysis.time.unit_select", "composer.analysis.time",
        "composer.synthesis", "composer.report",
    ]
    payload = result.to_dict()
    assert [o.order_id for o in bind_plan(payload).work_orders] == ["build-prepare", "space-01"]
    payload["metadata"]["judge_result"] = {"selected_candidates": []}
    with pytest.raises(ValueError, match="selected candidate"):
        bind_plan(payload)


def test_two_stage_composers_select_units_before_free_form_chain_generation():
    model = Model()
    result = plan(model, "all")
    assert result.success
    assert result.metadata["model_calls"] == 9
    for axis, selection_stage, compose_stage in (
        ("space", "composer.analysis.space.unit_select", "composer.analysis.space"),
        ("time", "composer.analysis.time.unit_select", "composer.analysis.time"),
        ("experiment", "composer.experiment.unit_select", "composer.experiment"),
    ):
        assert model.stages.index(selection_stage) < model.stages.index(compose_stage)
        generation = model.contexts[model.stages.index(compose_stage)]
        assert "unit_summaries" not in generation
        assert generation["unit_selection"]["selected_unit_ids"]
        assert {card["id"] for card in generation["selected_unit_cards"]} == set(
            generation["unit_selection"]["selected_unit_ids"]
        )
        candidate = result.metadata["analysis_candidates"][axis][0]
        assert candidate["unit_ids"] == [ref["unit_id"] for ref in candidate["unit_references"]]


def test_candidates_cannot_cite_units_that_were_not_selected():
    model = Model({"composer.analysis.space": {"candidates": [{
        "candidate_id": "space-bad", "analysis": "Compare regions.",
        "unit_references": [{"unit_id": "axis_feature_dynamics", "reason": "Not selected."}],
    }]}})
    result = plan(model, "space")
    assert not result.success
    assert result.metadata["discarded_candidates"]["space"][0]["candidate_id"] == "space-bad"
    assert "unselected Unit" in result.metadata["discarded_candidates"]["space"][0]["reason"]


def test_unsupported_component_stops_after_unit_selection():
    model = Model({"composer.analysis.space.unit_select": {
        "support_status": "unsupported", "selected_units": [],
        "question_analysis": "No spatial observations are available.",
    }})
    result = plan(model, "space")
    assert not result.success
    assert "composer.analysis.space" not in model.stages
    assert result.metadata["axis_status"]["space"] == "unsupported"


def test_skill_priority_and_full_worker_text():
    compiler = ModularPlanCompiler()
    item = {"unit_ids": ["transcriptional_perturbation_prediction"]}
    assert compiler._skills_for(item, "experiment") == ("cpa_perturbation_response",)
    assert compiler._skills_for({"skill_ids": ["unknown"]}, "space") == ("spatial_basic",)
    payload = plan(Model()).to_dict()
    candidate = payload["metadata"]["analysis_candidates"]["space"][0]
    candidate.update(unit_ids=["spatial_domain_identification"], skill_ids=["rna_velocity", "rna_velocity"])
    order = compiler.compile(payload).work_orders[-1]
    assert order.skill_ids == ("rna_velocity",)
    body = compiler.skills["rna_velocity"].body
    assert len(body) > 5200
    assert json.loads(_skill_context(order, compiler.skills)) == {"rna_velocity": body}


def test_separate_output_directories_and_changed_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "OpenAIModel", lambda *args, **kwargs: Model())
    source = tmp_path / "my data" / "section.csv"
    source.parent.mkdir()
    source.write_text("x\n1\n", encoding="utf-8")
    saved = tmp_path / "reports" / "plan.json"
    compiled = tmp_path / "orders" / "nested" / "compiled.json"
    assert cli.main(["--request", "Compare regions.", "--model", "offline",
                     "--artifact", "my data/section.csv", "--output", str(saved),
                     "--compile-output", str(compiled), "--quiet"]) == 0
    monkeypatch.chdir(source.parent)
    for path in (saved, compiled):
        order_plan = bind_plan(json.loads(path.read_text(encoding="utf-8")))
        uri = order_plan.work_orders[0].input_artifacts[0].uri
        assert not Path(uri).is_absolute()
        resolved = resolve_files(order_plan, path.parent)
        assert all(Path(o.input_artifacts[0].uri) == source for o in resolved.work_orders)


def test_logical_uris_remain_opaque_until_act(tmp_path):
    uri = "s3://example/section.h5ad"
    ref = ArtifactRef("sample", uri)
    assert cli._relative_inputs((ref,), tmp_path / "plan.json") == (ref,)
    compiled = ModularPlanCompiler().compile(plan(Model()).to_dict(), input_artifacts=(ref,))
    with pytest.raises(ValueError, match="local path"):
        resolve_files(compiled, tmp_path)


def test_empty_plan_never_enters_act(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Act must not start when analysis is unavailable")

    monkeypatch.setattr(cli, "OpenAIModel", lambda *args, **kwargs: Model())
    monkeypatch.setattr(act_cli, "main", fail)
    monkeypatch.setattr(OpenHandsAdapter, "execute", fail)
    run = tmp_path / "run"
    assert cli.main(["--request", "Compare times.", "--composer", "time", "--model", "offline",
                     "--artifact", "sample.csv", "--run-dir", str(run),
                     "--analysis-python", "python"]) == 1
    cycle = run / "cycle-001"
    assert (cycle / "composer_result.json").is_file()
    assert not (cycle / "scientific_plan.json").exists()
    assert not (cycle / "act").exists()
    with pytest.raises(SystemExit) as exc:
        report_cli.main(["--input", str(cycle / "composer_result.json")])
    assert exc.value.code != 0
    assert not (cycle / "composer_result.md").exists()
