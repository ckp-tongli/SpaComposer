import json

from spacomposer.refine import RefineAgent, RefineResourceRetriever


class FakeReply:
    content = json.dumps({
        "scientific_object": "macrophage state",
        "objective": "test a spatial niche mechanism",
        "gaps": ["replicate structure"],
        "refined_hypothesis": "A local niche is associated with ECM activity.",
        "analysis_chain": [{
            "step_id": "step-1",
            "depends_on": [],
            "analysis_unit_ids": ["data_profile"],
            "skill_ids": [],
            "expected_output": "profile",
        }],
        "alternative_explanations": ["composition effect"],
        "validation_plan": ["donor-level sensitivity analysis"],
        "statistical_constraints": ["retain biological replicates"],
        "uncertainty": "medium",
    })


class FakeModel:
    model = "fake"

    def __init__(self):
        self.calls = 0

    def generate(self, messages, **kwargs):
        self.calls += 1
        return FakeReply()


def test_retriever_loads_local_units_and_skills():
    resources = RefineResourceRetriever().retrieve(
        __import__("spacomposer.refine", fromlist=["RefineInput"]).RefineInput(
            seed="spatial macrophage niche ECM state",
        )
    )
    assert resources.analysis_units
    assert resources.skills


def test_refine_is_free_form_and_one_call():
    model = FakeModel()
    result = RefineAgent(model).run(
        "I want to test whether a spatial niche maintains a macrophage ECM state."
    ).to_dict()
    assert model.calls == 1
    assert result["schema_version"] == "spacomposer/refined-plan/0.1"
    assert result["input_provenance"]["type"] == "free_text_seed"
    assert result["analysis_chain"]
    assert result["alternative_explanations"]
    assert result["resource_retrieval"]["analysis_units"]

