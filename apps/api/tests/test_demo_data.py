from datetime import date

from nexus_iq.services.demo_data import build_demo_dataset


def test_demo_dataset_has_90_days_of_valid_metrics_and_campaign_history() -> None:
    dataset = build_demo_dataset(date(2026, 12, 12))

    assert len(dataset["daily_metrics"]) == 90
    assert len(dataset["leads"]) == 48
    assert len(dataset["campaigns"]) == 4
    assert len(dataset["campaign_metrics"]) == 120
    assert all(row["conversions"] <= row["visitors"] for row in dataset["daily_metrics"])
    assert all(row["clicks"] <= row["impressions"] for row in dataset["campaign_metrics"])
    assert all(row["conversions"] <= row["clicks"] for row in dataset["campaign_metrics"])


def test_demo_dataset_is_deterministic_for_a_fixed_date_and_has_lead_funnel_mix() -> None:
    first = build_demo_dataset(date(2026, 12, 12))
    second = build_demo_dataset(date(2026, 12, 12))

    assert first == second
    statuses = {row["status"] for row in first["leads"]}
    assert {"new", "qualified", "contacted", "converted", "lost"} <= statuses
    assert len({row["email"] for row in first["leads"]}) == 48


def test_demo_campaigns_include_distinct_channels_and_performance() -> None:
    dataset = build_demo_dataset(date(2026, 12, 12))

    assert {row["channel"] for row in dataset["campaigns"]} >= {"linkedin", "google", "meta", "email"}
    totals = {
        row["campaign_index"]: sum(
            metric["revenue"] for metric in dataset["campaign_metrics"]
            if metric["campaign_index"] == row["campaign_index"]
        )
        for row in dataset["campaigns"]
    }
    assert len(set(totals.values())) > 1
