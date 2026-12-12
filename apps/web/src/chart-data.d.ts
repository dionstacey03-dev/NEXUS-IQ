export type DailyChartPoint = { date: string; revenue: number; spend: number };
export type CampaignChartPoint = { id: string; name: string; channel: string; revenue: number; spend: number; return_on_ad_spend?: number | null };
export type ChartSummary = { daily: DailyChartPoint[]; campaigns: { id: string; name: string; channel: string; revenue: number; spend: number; roas: number | null }[]; totalRevenue: number; totalSpend: number; bestCampaign: { id: string; name: string; channel: string; revenue: number; spend: number; roas: number | null } | null };
export function buildChartSummary(points: DailyChartPoint[], campaigns: CampaignChartPoint[]): ChartSummary;
