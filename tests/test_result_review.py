import json
from dataclasses import replace
from pathlib import Path

import pytest

from spacomposer.contracts import ArtifactRef, ExpectedOutput, ScientificPlan, WorkOrder
from spacomposer.llm import ChatMessage
from spacomposer.result_review import CycleController, review_execution
from spacomposer.review_cli import choose_follow_up


class FakeReviewer:
    def generate(self, messages, timeout_seconds=None):
        from spacomposer.llm import ChatMessage

        return ChatMessage(
            "assistant",
            json.dumps({
                "executive_interpretation": "One direction produced a validated result.",
                "analysis_reviews": [{
                    "order_id": "space-01",
                    "main_result": "The output table was created.",
                    "interpretation": "The direction is ready for scientific inspection.",
                    "evidence_refs": ["space-01/table"],
                    "confidence": "moderate",
                    "alternative_explanations": ["Sampling differences may contribute."],
                    "limitations": ["Only one section was supplied."],
                    "next_action": "Compare at sample level.",
                }],
                "cross_analysis_interpretation": "The failed direction cannot be combined as evidence.",
                "unresolved_questions": ["Why did the temporal task fail?"],
                "recommended_action": "continue",
                "recommendation_reason": "A technical failure remains.",
            }),
        )


def make_plan(tmp_path: Path):
    output = tmp_path / "table.csv"
    output.write_text("group,value\nA,1\n", encoding="utf-8")
    return ScientificPlan(
        run_id="run-review",
        user_request="Find spatial structure.",
        work_orders=(
            WorkOrder(
                run_id="run-review", order_id="space-01", objective="Find domains.",
                task_kind="analysis", input_artifacts=(ArtifactRef("input", "tissue.h5ad"),),
                method_card_ids=(), expected_outputs=(ExpectedOutput("table", "csv", "Results", "table.csv"),),
            ),
            WorkOrder(
                run_id="run-review", order_id="time-01", objective="Find dynamics.",
                task_kind="analysis", input_artifacts=(ArtifactRef("input", "tissue.h5ad"),),
                method_card_ids=(),
            ),
        ),
    ), output


def test_review_collects_evidence_and_persists_continue_context(tmp_path):
    plan, output = make_plan(tmp_path)
    execution = {
        "run_id": "run-review",
        "reports": [
            {
                "order_id": "space-01", "protocol_status": "completed", "execution_status": "completed",
                "contract_compliance": "passed", "termination_reason": "validated_outputs",
                "summary": "Created table.", "artifacts": [{"artifact_id": "table", "uri": str(output)}],
                "validation_results": {"csv": {"passed": True}}, "errors": [],
            },
            {
                "order_id": "time-01", "protocol_status": "failed", "execution_status": "failed",
                "contract_compliance": "failed", "termination_reason": "error",
                "summary": "Failed.", "artifacts": [], "validation_results": {}, "errors": ["missing input"],
            },
        ],
    }
    out = tmp_path / "review"
    collected, review, report, state = review_execution(
        plan, execution, model=FakeReviewer(), output_directory=out,
        decision="continue", user_feedback="Prioritize sample-level validation.",
    )
    assert collected.counts["completed_supported"] == 1
    assert collected.counts["failed_technical"] == 1
    assert review.recommended_action == "continue"
    assert "space-01/table" in report
    assert state is not None
    context = json.loads((out / "next_cycle_context.json").read_text(encoding="utf-8"))
    assert context["completed_orders"] == ["space-01"]
    assert context["user_feedback"] == "Prioritize sample-level validation."
    assert (out / "result_report.md").is_file()
    next_request = (out / "next_cycle_request.md").read_text(encoding="utf-8")
    assert "Prioritize sample-level validation." in next_request
    assert "space-01" in next_request


def test_deterministic_fallback_marks_missing_report_as_not_executed(tmp_path):
    plan, _ = make_plan(tmp_path)
    collected, review, report, _ = review_execution(plan, {"run_id": plan.run_id, "reports": []})
    assert collected.counts["not_executed"] == 2
    assert review.recommended_action == "continue"
    assert "not_executed" in report


def scientific_run(tmp_path):
    plan, table = make_plan(tmp_path)
    note = tmp_path / "findings.md"
    note.write_text("Mean signal 1 in A. Single donor.", encoding="utf-8")
    plan = replace(plan, research_context={"original_request": "Study tissue.", "data_profile": {"n": 1}})
    execution = {"run_id": plan.run_id, "reports": [
        {"order_id": "space-01", "execution_status": "completed", "artifacts": [
            {"artifact_id": "table", "uri": str(table)},
            {"artifact_id": "findings", "uri": str(note)},
        ]},
        {"order_id": "time-01", "execution_status": "failed", "errors": ["No stage metadata"],
         "artifacts": [{"artifact_id": "table", "uri": str(table)}]},
    ]}
    return plan, execution


class BiologicalReviewer:
    def __init__(self, ref="space-01/findings"):
        self.ref = ref
        self.inputs = []

    def generate(self, messages, timeout_seconds=None):
        self.inputs.append((json.loads(messages[1].content), timeout_seconds))
        return ChatMessage("assistant", json.dumps({
            "title": "Regional signal",
            "executive_interpretation": "A single donor contributes the measurements.",
            "findings": [{"title": "Region A", "result": "Mean signal 1 in A.",
                          "interpretation": "A cell composition effect is plausible.",
                          "alternative": "Variation within the cell population.",
                          "evidence_refs": [self.ref]}],
            "cross_analysis_interpretation": "Timing remains unresolved.",
            "unresolved_questions": ["Does the pattern persist within cell types?"],
            "recommended_action": "continue",
        }))


def test_biological_review_and_replanning(tmp_path, monkeypatch):
    plan, execution = scientific_run(tmp_path)
    reviewer = BiologicalReviewer()
    out = tmp_path / "review"
    run, review, report, state = review_execution(
        plan, execution, output_directory=out, model=reviewer, timeout_seconds=27,
    )
    (context, timeout), = reviewer.inputs
    assert timeout == 27 and context["research_context"]["data_profile"]["n"] == 1
    assert "Single donor" in context["eligible_evidence"]["space-01/findings"]
    assert "time-01/table" not in context["eligible_evidence"]
    assert "Biological interpretation" in report and "cell composition effect" in report
    assert state.status == "awaiting_decision"
    monkeypatch.setattr("builtins.input", lambda _: "1")
    decision, question = choose_follow_up(review)
    controller = CycleController(out)
    controller.save(run, review, state.result_report, decision=decision, user_feedback=question)
    request = (out / "next_cycle_request.md").read_text(encoding="utf-8")
    assert "Study tissue." in request and "Mean signal 1" in request and "within cell types?" in request
    assert "time-01/table" not in request and "No stage metadata" in request
    assert len(reviewer.inputs) == 1
    closed = controller.save(run, review, state.result_report, decision="stop")
    assert closed.status == "closed" and not (out / "next_cycle_context.json").exists()


@pytest.mark.parametrize("ref", ["time-01/table", "space-01/missing", "space-01/validation"])
def test_unsupported_claims_are_excluded(tmp_path, ref):
    plan, execution = scientific_run(tmp_path)
    _, review, report, _ = review_execution(plan, execution, model=BiologicalReviewer(ref))
    assert review.reviewer_status == "deterministic_fallback"
    assert "cell composition effect" not in report


def test_prediction_and_run_identity(tmp_path):
    plan, execution = scientific_run(tmp_path)
    plan = replace(plan, work_orders=(replace(plan.work_orders[0], task_kind="experiment_analysis"), plan.work_orders[1]))
    _, _, report, _ = review_execution(plan, execution, model=BiologicalReviewer())
    assert "Model prediction" in report
    with pytest.raises(ValueError, match="run_id"):
        review_execution(plan, dict(execution, run_id="unrelated"))


@pytest.mark.parametrize("answers,expected", [
    (["c", "Assess density"], ("continue", "Assess density")),
    (["r", "Add stage metadata"], ("repair", "Add stage metadata")),
    (["s"], ("stop", "")),
])
def test_manual_decision(tmp_path, monkeypatch, answers, expected):
    _, review, _, _ = review_execution(*scientific_run(tmp_path), model=BiologicalReviewer())
    choices = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _: next(choices))
    assert choose_follow_up(review) == expected
