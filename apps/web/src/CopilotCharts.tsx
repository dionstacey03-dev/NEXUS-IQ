import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ChartSummary } from "./chart-data.mjs";

export default function CopilotCharts({data,currency}:{data:ChartSummary;currency:string}) {
  const money=(value:number)=>new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:0}).format(value);
  const daily=data.daily;
  const campaigns=data.campaigns.slice(0,5);
  const hasRevenue=daily.some(point=>point.revenue>0);
  const tooltipStyle={background:"#10192b",border:"1px solid #465273",borderRadius:9,color:"#edf0fa",fontSize:11};
  return <section className="copilot-visuals" aria-label="Business performance charts">
    <div className="copilot-visuals-heading"><div><b>Performance visuals</b><span>Hover or focus chart points to inspect exact values.</span></div><span className="copilot-live-label">DATABASE</span></div>
    <div className="copilot-chart-grid">
      <article className="copilot-chart-card"><div className="copilot-chart-title"><div><b>Revenue trend</b><small>Daily revenue</small></div><strong>{money(data.totalRevenue)}</strong></div>
        {hasRevenue?<div className="copilot-interactive-chart" role="group" aria-label="Interactive daily revenue chart"><ResponsiveContainer width="100%" height={220}>
          <LineChart data={daily} margin={{top:12,right:12,bottom:4,left:4}} accessibilityLayer>
            <CartesianGrid stroke="#34415d" strokeDasharray="4 5" vertical={false}/>
            <XAxis dataKey="date" tick={{fill:"#8996b4",fontSize:9}} tickFormatter={(value:string)=>new Date(value+"T00:00:00").toLocaleDateString(undefined,{day:"numeric",month:"short"})} minTickGap={28}/>
            <YAxis tick={{fill:"#8996b4",fontSize:9}} tickFormatter={(value:number)=>new Intl.NumberFormat(undefined,{notation:"compact",maximumFractionDigits:1}).format(value)} width={42}/>
            <Tooltip contentStyle={tooltipStyle} labelStyle={{color:"#bcb4ff"}} formatter={(value)=>[money(Number(value)),"Revenue"]} labelFormatter={(label)=>new Date(String(label)+"T00:00:00").toLocaleDateString()}/>
            <Line type="monotone" dataKey="revenue" name="Revenue" stroke="#a99aff" strokeWidth={2.5} dot={false} activeDot={{r:5,stroke:"#d8d1ff",strokeWidth:2}}/>
          </LineChart>
        </ResponsiveContainer></div>:<div className="copilot-chart-empty">No revenue records in this period.</div>}
      </article>
      <article className="copilot-chart-card"><div className="copilot-chart-title"><div><b>Campaign comparison</b><small>Revenue versus spend · top 5 by revenue</small></div></div>
        {campaigns.length?<div className="copilot-interactive-chart" role="group" aria-label="Interactive campaign revenue and spend chart"><ResponsiveContainer width="100%" height={Math.max(220,campaigns.length*58)}>
          <BarChart data={campaigns} layout="vertical" margin={{top:8,right:16,bottom:4,left:8}} accessibilityLayer>
            <CartesianGrid stroke="#34415d" strokeDasharray="4 5" horizontal={false}/>
            <XAxis type="number" tick={{fill:"#8996b4",fontSize:9}} tickFormatter={(value:number)=>new Intl.NumberFormat(undefined,{notation:"compact",maximumFractionDigits:1}).format(value)}/>
            <YAxis type="category" dataKey="name" width={88} tick={{fill:"#d0d7e8",fontSize:9}}/>
            <Tooltip contentStyle={tooltipStyle} formatter={(value)=>[money(Number(value))]}/>
            <Legend wrapperStyle={{fontSize:10,color:"#aeb8d0"}}/>
            <Bar dataKey="revenue" name="Revenue" fill="#9286f0" radius={[0,4,4,0]}/>
            <Bar dataKey="spend" name="Spend" fill="#55b9a0" radius={[0,4,4,0]}/>
          </BarChart>
        </ResponsiveContainer></div>:<div className="copilot-chart-empty">No campaign performance records in this period.</div>}
      </article>
    </div>
    {data.bestCampaign&&<div className="copilot-best-campaign"><span>TOP CAMPAIGN BY REVENUE</span><b>{data.bestCampaign.name}</b><strong>{money(data.bestCampaign.revenue)}</strong><small>{data.bestCampaign.roas===null?"ROAS unavailable because spend is zero":data.bestCampaign.roas.toFixed(2)+"× return on ad spend"}</small></div>}
  </section>;
}
