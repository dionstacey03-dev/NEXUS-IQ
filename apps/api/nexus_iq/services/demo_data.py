from datetime import date, timedelta

LEAD_NAMES = [
    ("Amaya Perera", "Ceylon Creative", "linkedin", "qualified", 88),
    ("Kasun Fernando", "Lanka Retail Co", "website", "converted", 96),
    ("Nethmi Silva", "Serendib Foods", "referral", "qualified", 84),
    ("Dilan Jayawardena", "Aero Lanka", "google", "contacted", 72),
    ("Hiruni Wijesinghe", "Pearl Hotels", "linkedin", "qualified", 91),
    ("Tharindu De Alwis", "Kandy Ventures", "website", "new", 54),
    ("Ayesha Rahman", "Colombo Wellness", "instagram", "qualified", 86),
    ("Ravindu Gunasekara", "Island Logistics", "google", "lost", 31),
    ("Dinithi Senanayake", "Cinnamon Living", "referral", "converted", 94),
    ("Mohamed Rifai", "MetroTech LK", "linkedin", "qualified", 89),
    ("Shenali Dias", "Lanka Learning", "website", "contacted", 68),
    ("Isuru Madushan", "GreenLeaf Exports", "google", "new", 47),
]

CAMPAIGNS = [
    {"name": "Island Growth — LinkedIn", "channel": "linkedin", "budget": 180000,
     "base_spend": 4200, "base_revenue": 15800, "impressions": 18500, "ctr": 0.052, "cvr": 0.11},
    {"name": "Search Intent — Google", "channel": "google", "budget": 240000,
     "base_spend": 6100, "base_revenue": 20400, "impressions": 26000, "ctr": 0.061, "cvr": 0.095},
    {"name": "Discover Sri Lanka — Meta", "channel": "meta", "budget": 150000,
     "base_spend": 3900, "base_revenue": 9800, "impressions": 31000, "ctr": 0.038, "cvr": 0.072},
    {"name": "Customer Return — Email", "channel": "email", "budget": 90000,
     "base_spend": 1700, "base_revenue": 12400, "impressions": 12500, "ctr": 0.084, "cvr": 0.16},
]


def build_demo_dataset(today: date) -> dict:
    """Build a deterministic, clearly synthetic Sri Lankan SMB dataset."""
    daily_metrics = []
    for offset in range(89, -1, -1):
        day = today - timedelta(days=offset)
        weekday_factor = 1.18 if day.weekday() < 5 else 0.72
        trend = 0.82 + (89 - offset) * 0.0032
        visitors = int((430 + (offset * 7 % 145)) * weekday_factor)
        conversions = max(1, int(visitors * (0.031 + (offset % 6) * 0.002)))
        spend = round((5200 + (offset * 193 % 2100)) * trend, 2)
        revenue = round((14800 + (offset * 617 % 8200)) * trend * weekday_factor, 2)
        daily_metrics.append({
            "metric_date": day, "revenue": revenue, "spend": spend,
            "visitors": visitors, "conversions": min(conversions, visitors),
        })

    leads = []
    for index in range(48):
        name, company, source, status, score = LEAD_NAMES[index % len(LEAD_NAMES)]
        leads.append({
            "full_name": name if index < 12 else f"{name.split()[0]} {name.split()[-1]} {index + 1}",
            "email": f"demo.lead{index + 1:02d}@example.com",
            "company": company, "source": source,
            "status": status if index % 4 else ("new" if index % 8 == 0 else status),
            "score": max(10, min(99, score + ((index * 7) % 13) - 6)),
            "created_at": today - timedelta(days=(index * 11) % 90),
        })

    campaigns = []
    campaign_metrics = []
    for campaign_index, campaign in enumerate(CAMPAIGNS):
        campaigns.append({
            "campaign_index": campaign_index,
            "name": campaign["name"], "channel": campaign["channel"],
            "status": "active" if campaign_index < 3 else "completed",
            "budget": campaign["budget"],
            "starts_at": today - timedelta(days=90),
            "ends_at": today + timedelta(days=30) if campaign_index < 3 else today,
        })
        for offset in range(29, -1, -1):
            day = today - timedelta(days=offset)
            factor = 0.78 + ((offset * (campaign_index + 3)) % 17) / 35
            spend = round(campaign["base_spend"] * factor, 2)
            impressions = int(campaign["impressions"] * factor)
            clicks = int(impressions * campaign["ctr"])
            conversions = int(clicks * campaign["cvr"])
            revenue = round(campaign["base_revenue"] * factor, 2)
            campaign_metrics.append({
                "campaign_index": campaign_index, "metric_date": day,
                "spend": spend, "impressions": impressions, "clicks": clicks,
                "conversions": min(conversions, clicks), "revenue": revenue,
            })

    return {
        "daily_metrics": daily_metrics,
        "leads": leads,
        "campaigns": campaigns,
        "campaign_metrics": campaign_metrics,
    }
