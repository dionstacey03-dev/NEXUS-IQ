from __future__ import annotations

from typing import Any

_CURRENCY_SYMBOLS = {"USD": "$"}


def _money(value: float, currency: str = "USD") -> str:
    code = currency.upper()
    symbol = _CURRENCY_SYMBOLS.get(code)
    if symbol:
        return f"{symbol}{value:,.2f}"
    return f"{code} {value:,.2f}"


def answer_business_question(question: str, context: dict[str, Any]) -> dict[str, Any]:
    metrics = context["metrics"]
    campaigns = context.get("campaigns", [])
    currency = context.get("currency", "USD")
    has_data = bool(metrics.get("recorded_days") or metrics.get("leads") or campaigns)
    if not has_data:
        return {
            "answer": (
                "No recorded business data is available for this workspace and date range yet. "
                "Add daily metrics, leads, or campaign results before asking for a performance analysis."
            ),
            "sources": [],
            "recommendations": [{
                "title": "Start recording daily metrics",
                "reason": "The workspace has no recorded revenue, spend, visitor, or conversion data in this range.",
                "action": "Add today's revenue, spend, visitors, and conversions in Analytics.",
                "approval_required": True,
            }],
        }

    revenue = float(metrics.get("revenue") or 0)
    spend = float(metrics.get("spend") or 0)
    visitors = int(metrics.get("visitors") or 0)
    conversions = int(metrics.get("conversions") or 0)
    leads = int(metrics.get("leads") or 0)
    qualified = int(metrics.get("qualified_leads") or 0)
    conversion_rate = conversions / visitors * 100 if visitors else 0
    qualification_rate = qualified / leads * 100 if leads else 0
    roi = (revenue - spend) / spend * 100 if spend else None

    q = question.casefold()
    if any(word in q for word in ("revenue", "sales", "income", "earning")):
        answer = (
            f"Workspace {context['organization']} recorded {_money(revenue, currency)} in revenue "
            f"over the last {context['range_days']} days. "
            f"The data contains {metrics.get('recorded_days', 0)} recorded metric days."
        )
    elif any(word in q for word in ("lead", "prospect", "qualification")):
        answer = (
            f"There are {leads:,} leads, of which {qualified:,} are qualified "
            f"({qualification_rate:.2f}% qualification rate) in the selected range. "
            "Lead counts are based on records created within this range."
        )
    elif any(word in q for word in ("campaign", "roas", "advert", "marketing")):
        if campaigns:
            best = max(campaigns, key=lambda item: float(item.get("return_on_ad_spend") or 0))
            answer = (
                f"There are {len(campaigns)} campaigns with recorded performance. "
                f"{best['name']} has the highest recorded return on ad spend at "
                f"{float(best.get('return_on_ad_spend') or 0):.2f}x. "
                "Compare campaign results over the same reporting window before reallocating budget."
            )
        else:
            answer = "There are no campaigns with recorded performance in this workspace yet."
    elif any(word in q for word in ("conversion", "visitor", "traffic")):
        answer = (
            f"The workspace recorded {visitors:,} visitors and {conversions:,} conversions, "
            f"giving a conversion rate of {conversion_rate:.2f}% over the selected range."
        )
    else:
        roi_text = f"{roi:.2f}%" if roi is not None else "not available because spend is zero"
        answer = (
            f"For the last {context['range_days']} days, the workspace recorded "
            f"{_money(revenue, currency)} revenue and {_money(spend, currency)} spend. Visitors: {visitors:,}; "
            f"conversions: {conversions:,} ({conversion_rate:.2f}% conversion rate); "
            f"leads: {leads:,}; qualified leads: {qualified:,}. Revenue less recorded spend "
            f"is {_money(revenue - spend, currency)}. Simple return on spend: {roi_text}. "
            "These figures reflect recorded workspace data, not a forecast."
        )

    recommendations: list[dict[str, Any]] = []
    if leads and qualification_rate < 30:
        recommendations.append({
            "title": "Investigate lead qualification",
            "reason": f"Only {qualification_rate:.1f}% of recorded leads are qualified.",
            "action": "Review lead sources and qualification criteria with the sales team.",
            "approval_required": True,
        })
    if spend > revenue and spend > 0:
        recommendations.append({
            "title": "Review marketing spend",
            "reason": f"Recorded spend ({_money(spend, currency)}) is higher than recorded revenue ({_money(revenue, currency)}).",
            "action": "Compare campaign-level performance and verify attribution before changing budgets.",
            "approval_required": True,
        })
    if visitors and conversion_rate < 2:
        recommendations.append({
            "title": "Investigate conversion friction",
            "reason": f"The recorded conversion rate is {conversion_rate:.2f}%.",
            "action": "Review landing-page experience, audience fit, and conversion tracking.",
            "approval_required": True,
        })
    if not recommendations:
        recommendations.append({
            "title": "Keep tracking performance",
            "reason": "No high-confidence threshold-based issue was identified from the available summary.",
            "action": "Continue recording daily metrics and compare campaign results over consistent date ranges.",
            "approval_required": True,
        })

    return {
        "answer": answer,
        "sources": ["workspace_metrics"] + (["campaign_performance"] if campaigns else []),
        "recommendations": recommendations,
    }
