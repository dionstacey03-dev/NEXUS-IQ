export function buildChartSummary(points, campaigns) {
  const daily = Array.isArray(points) ? points.map((point) => ({
    date: String(point.date),
    revenue: Math.max(0, Number(point.revenue) || 0),
    spend: Math.max(0, Number(point.spend) || 0),
  })) : [];
  const campaignRows = Array.isArray(campaigns) ? campaigns.map((campaign) => ({
    id: String(campaign.id),
    name: String(campaign.name),
    channel: String(campaign.channel),
    revenue: Math.max(0, Number(campaign.revenue) || 0),
    spend: Math.max(0, Number(campaign.spend) || 0),
    roas: campaign.return_on_ad_spend == null ? null : Math.max(0, Number(campaign.return_on_ad_spend) || 0),
  })).sort((a, b) => b.revenue - a.revenue) : [];
  return {
    daily,
    campaigns: campaignRows,
    totalRevenue: daily.reduce((sum, point) => sum + point.revenue, 0),
    totalSpend: daily.reduce((sum, point) => sum + point.spend, 0),
    bestCampaign: campaignRows.find((campaign) => campaign.revenue > 0) ?? null,
  };
}
