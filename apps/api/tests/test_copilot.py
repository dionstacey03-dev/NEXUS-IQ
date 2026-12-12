from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app
from nexus_iq.services.copilot import answer_business_question

SAMPLE_CONTEXT = {
    "organization": "Acme Studio",
    "range_days": 30,
    "metrics": {
        "revenue": 12500.0,
        "spend": 2500.0,
        "visitors": 5000,
        "conversions": 250,
        "leads": 80,
        "qualified_leads": 16,
        "recorded_days": 20,
    },
    "campaigns": [
        {"name": "Spring launch", "channel": "social", "spend": 1000.0,
         "revenue": 5000.0, "impressions": 10000, "clicks": 500,
         "conversions": 50, "return_on_ad_spend": 5.0,
         "click_through_rate": 5.0, "conversion_rate": 10.0},
    ],
}


def test_copilot_answers_revenue_question_from_workspace_data() -> None:
    answer = answer_business_question("How much revenue did we make?", SAMPLE_CONTEXT)
    assert "$12,500.00" in answer["answer"]
    assert "workspace_metrics" in answer["sources"]


def test_copilot_recommends_investigating_low_lead_qualification() -> None:
    answer = answer_business_question("What should we improve?", SAMPLE_CONTEXT)
    assert any("qualification" in item["title"].lower() for item in answer["recommendations"])
    assert answer["recommendations"][0]["approval_required"] is True


def test_copilot_discloses_when_workspace_has_no_recorded_data() -> None:
    empty = {**SAMPLE_CONTEXT, "metrics": {**SAMPLE_CONTEXT["metrics"], "recorded_days": 0,
             "revenue": 0, "spend": 0, "visitors": 0, "conversions": 0, "leads": 0,
             "qualified_leads": 0}, "campaigns": []}
    answer = answer_business_question("How is the business doing?", empty)
    assert "No recorded business data" in answer["answer"]
    assert answer["sources"] == []


def test_copilot_api_requires_authentication() -> None:
    response = TestClient(create_app()).post(
        f"/api/v1/organizations/{uuid4()}/copilot/ask",
        json={"question": "How is my business performing?"},
    )
    assert response.status_code == 401


def test_copilot_formats_demo_workspace_money_in_lkr() -> None:
    context = {**SAMPLE_CONTEXT, "currency": "LKR"}
    answer = answer_business_question("How much revenue did we make?", context)
    assert "LKR 12,500.00" in answer["answer"]


def test_copilot_does_not_format_non_usd_currencies_as_dollars() -> None:
    context = {**SAMPLE_CONTEXT, "currency": "EUR"}
    answer = answer_business_question("How much revenue did we make?", context)
    assert "EUR 12,500.00" in answer["answer"]
    assert "$12,500.00" not in answer["answer"]
