import { useEffect, useState } from "react";
import { getAuthToken } from "./auth-client";
import { Target, Zap } from "lucide-react";

type CampaignPerf={id:string;name:string;channel:string;spend:number;impressions:number;clicks:number;conversions:number;revenue:number;click_through_rate:number;conversion_rate:number;return_on_ad_spend:number|null};
function useWorkspaceApi(organizationId:string) {
  const base=(import.meta.env.VITE_API_BASE_URL || "http://localhost:8000")+"/api/v1/organizations/"+organizationId;
  return async function request(path:string,options:RequestInit={}) {
    const token=await getAuthToken();
    if(!token)throw new Error("Your session expired. Please sign in again.");
    const response=await fetch(base+path,{...options,headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json",...(options.headers||{})}});
    const data=response.status===204?null:await response.json().catch(()=>({detail:"Unexpected server response"}));
    if(!response.ok)throw new Error(data?.detail||"Request failed");
    return data;
  };
}
type AutomationWorkflow={id:string;name:string;description:string|null;trigger_type:string;action_type:string;action_config:Record<string,string>;is_active:boolean;run_count:number;last_run_status:string|null};
type AutomationRun={id:string;workflow_id:string;status:string;trigger_source:string;result:Record<string,unknown>;error_message:string|null;started_at:string};
export function AutomationsPanel({organizationId}:{organizationId:string}) {
  const request=useWorkspaceApi(organizationId);
  const [items,setItems]=useState<AutomationWorkflow[]>([]);
  const [runs,setRuns]=useState<AutomationRun[]>([]);
  const [name,setName]=useState("");
  const [description,setDescription]=useState("");
  const [trigger,setTrigger]=useState("manual");
  const [action,setAction]=useState("create_audit_note");
  const [note,setNote]=useState("Review the latest business activity.");
  const [leadStatus,setLeadStatus]=useState("qualified");
  const [leadId,setLeadId]=useState("");
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  async function refresh(){
    setLoading(true);setError("");
    try{const [workflowResult,runResult]=await Promise.all([request("/automations"),request("/automation-runs?limit=20")]);setItems(workflowResult.data);setRuns(runResult.data);}
    catch(e){setError(e instanceof Error?e.message:"Unable to load automations");}
    finally{setLoading(false);}
  }
  useEffect(()=>{void refresh();},[organizationId]);
  async function create(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try{
      await request("/automations",{method:"POST",body:JSON.stringify({name,description:description||null,trigger_type:trigger,action_type:action,action_config:action==="create_audit_note"?{note}:{status:leadStatus}})});
      setName("");setDescription("");setNotice("Workflow saved. Activate it when you're ready.");await refresh();
    }catch(e){setError(e instanceof Error?e.message:"Unable to create workflow");}
    finally{setBusy(false);}
  }
  async function toggle(item:AutomationWorkflow){
    try{await request("/automations/"+item.id,{method:"PATCH",body:JSON.stringify({is_active:!item.is_active})});setNotice(item.is_active?"Workflow paused.":"Workflow activated.");await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Unable to update workflow");}
  }
  async function remove(item:AutomationWorkflow){
    if(!window.confirm("Delete workflow '"+item.name+"' and its execution history?"))return;
    setError("");setNotice("");
    try{await request("/automations/"+item.id,{method:"DELETE"});setNotice("Workflow and its history were deleted.");await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Unable to delete workflow");}
  }
  async function run(item:AutomationWorkflow){
    if(item.action_type==="update_lead_status"&&!leadId.trim()){setError("Enter the lead ID before running this workflow.");return;}
    if(!window.confirm("Run '"+item.name+"' now? This will perform its configured action in this workspace."))return;
    setBusy(true);setError("");setNotice("");
    try{await request("/automations/"+item.id+"/run"+(item.action_type==="update_lead_status"?"?lead_id="+encodeURIComponent(leadId.trim()):""),{method:"POST"});setNotice("Workflow executed successfully.");setLeadId("");await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Workflow execution failed");}
    finally{setBusy(false);}
  }
  return <div className="module-page">
    <div className="eyebrow"><span/> WORKFLOW OPERATIONS</div><h1>Automations</h1>
    <p className="module-description">Create tenant-scoped workflows, activate them deliberately, and inspect every manual execution.</p>
    <div className="module-callout"><Zap size={17}/><div><b>Controlled execution</b><span>Workflows never run silently. Manual runs require confirmation. Lead-created and lead-status-change triggers execute inside the same database transaction as the CRM update.</span></div></div>
    <form className="panel crm-form" onSubmit={create}>
      <h3>Create workflow</h3><div className="planner-fields">
        <input required minLength={2} maxLength={160} placeholder="Workflow name" value={name} onChange={e=>setName(e.target.value)}/>
        <input maxLength={500} placeholder="Description (optional)" value={description} onChange={e=>setDescription(e.target.value)}/>
        <select aria-label="Trigger type" value={trigger} onChange={e=>setTrigger(e.target.value)}><option value="manual">Manual run</option><option value="lead_created">When a lead is created</option><option value="lead_status_changed">When lead status changes</option></select>
        <select aria-label="Workflow action" value={action} onChange={e=>setAction(e.target.value)}><option value="create_audit_note">Record an audit note</option><option value="update_lead_status">Update a lead status</option></select>
        {action==="create_audit_note"?<textarea required maxLength={500} rows={3} value={note} onChange={e=>setNote(e.target.value)} placeholder="Audit note"/>:<><select value={leadStatus} onChange={e=>setLeadStatus(e.target.value)}>{["new","qualified","contacted","converted","lost"].map(s=><option key={s}>{s}</option>)}</select><input placeholder="Lead ID required when running" value={leadId} onChange={e=>setLeadId(e.target.value)}/></>}
        <button className="primary" disabled={busy}>{busy?"Saving…":"＋ Create workflow"}</button>
      </div>
    </form>
    {error&&<div className="crm-error" role="alert">{error}</div>}{notice&&<div className="notice" role="status">{notice}</div>}
    <div className="section-head"><div><h2>Workflow library</h2><p>{items.length} workflow{items.length===1?"":"s"} in this workspace.</p></div><button className="link" onClick={()=>void refresh()}>↻ Refresh</button></div>
    {loading?<div className="panel module-empty">Loading workflows…</div>:items.length===0?<div className="panel module-empty">No workflows yet. Create your first workflow above.</div>:<div className="module-grid">{items.map(item=><article className="panel module-card" key={item.id}><div className="module-card-icon"><Zap size={18}/></div><h3>{item.name}</h3><p>{item.description||"No description provided."}</p><small>{item.trigger_type.replaceAll("_"," ")} · {item.action_type.replaceAll("_"," ")}</small><p>{item.run_count} runs · Last: {item.last_run_status||"Never"}</p><div className="crm-actions"><button className="secondary" onClick={()=>void toggle(item)}>{item.is_active?"Pause":"Activate"}</button><button className="primary" disabled={busy||!item.is_active} onClick={()=>void run(item)}>Run now</button><button className="crm-delete" disabled={busy} onClick={()=>void remove(item)}>Delete</button></div></article>)}</div>}
    <div className="section-head"><div><h2>Execution history</h2><p>Recent workflow activity and outcomes.</p></div></div>
    <div className="panel crm-list">{runs.length===0?<div className="module-empty">No workflow executions recorded.</div>:runs.map(run=><article className="content-row" key={run.id}><div className="content-date">{new Date(run.started_at).toLocaleDateString()}</div><div className="crm-primary"><b>{items.find(item=>item.id===run.workflow_id)?.name||"Workflow"}</b><small>{run.trigger_source} · {new Date(run.started_at).toLocaleString()}</small></div><span className={"workflow-status "+run.status}>{run.status}</span>{run.error_message&&<small>{run.error_message}</small>}</article>)}</div>
  </div>;
}

export function GrowthInsightsPanel({organizationId,currency}:{organizationId:string;currency:string}) {
  const request=useWorkspaceApi(organizationId);
  const [overview,setOverview]=useState<{has_data:boolean;revenue:number;spend:number;visitors:number;conversions:number;leads:number;qualified_leads:number;conversion_rate:number;recorded_days:number}|null>(null);
  const [campaigns,setCampaigns]=useState<CampaignPerf[]>([]);
  const [days,setDays]=useState(30);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [featureAllowed,setFeatureAllowed]=useState<boolean|null>(null);
  useEffect(()=>{let cancelled=false;request("/billing/entitlements").then(data=>{if(!cancelled)setFeatureAllowed(Boolean(data.features?.growth_insights));}).catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Unable to load plan entitlements");});return()=>{cancelled=true;};},[organizationId]);
  useEffect(()=>{let cancelled=false;setLoading(true);Promise.all([request("/overview?days="+days),request("/campaigns/performance?days="+days)]).then(([summary,performance])=>{if(!cancelled){setOverview(summary);setCampaigns(performance.data);}}).catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Unable to load growth insights");}).finally(()=>{if(!cancelled)setLoading(false);});return()=>{cancelled=true;};},[organizationId,days]);
  const money=(value:number)=>new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:0}).format(value);
  const insights:string[]=[];
  if(overview?.has_data){
    if(overview.leads>0&&overview.qualified_leads/overview.leads<0.3)insights.push("Lead qualification is below 30%. Review lead sources and qualification criteria.");
    if(overview.visitors>0&&overview.conversion_rate<2)insights.push("Conversion rate is below 2%. Investigate landing-page friction and tracking.");
    if(overview.spend>overview.revenue&&overview.spend>0)insights.push("Recorded spend exceeds revenue. Verify attribution and campaign costs before reallocating budget.");
    const best=campaigns.filter(c=>c.return_on_ad_spend!==null).sort((a,b)=>(b.return_on_ad_spend||0)-(a.return_on_ad_spend||0))[0];
    if(best)insights.push(best.name+" leads recorded campaign ROAS at "+best.return_on_ad_spend+"×. Validate volume and margin before scaling.");
    if(!insights.length)insights.push("No threshold-based warning found in the selected records. Continue tracking consistently.");
  }
  return <div className="module-page"><div className="eyebrow"><span/> DECISION SUPPORT</div><h1>Growth insights</h1><p className="module-description">Evidence-led observations calculated from your workspace records. These are decision aids, not forecasts.</p>
    <div className="section-head"><div><h2>Analysis period</h2><p>Only recorded data is considered.</p></div><select className="secondary" value={days} onChange={e=>setDays(Number(e.target.value))}><option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>12 months</option></select></div>
    {error&&<div className="crm-error" role="alert">{error}</div>}
    {featureAllowed===false?<div className="panel module-empty">Growth Insights is included with the Growth and Scale demo plans. Upgrade this workspace to unlock it.</div>:loading?<div className="panel module-empty">Analysing workspace records…</div>:!overview?.has_data?<div className="panel module-empty">Not enough recorded business data to generate growth insights. Add daily metrics, leads or campaign results first.</div>:<>
      <div className="metrics analytics-metrics">{[[ "Revenue",money(overview.revenue) ],["Spend",money(overview.spend)],["Lead qualification",overview.leads?((overview.qualified_leads/overview.leads)*100).toFixed(1)+"%":"—"],["Conversion",overview.conversion_rate.toFixed(2)+"%"]].map(([label,value])=><article className="metric" key={label}><div className="metric-top"><span>{label}</span></div><strong>{value}</strong></article>)}</div>
      <div className="section-head"><div><h2>Observed opportunities and risks</h2><p>{insights.length} observations from the selected period.</p></div></div>
      <div className="module-grid">{insights.map((item,index)=><article className="panel module-card" key={index}><div className="module-card-icon"><Target size={18}/></div><p>{item}</p><small>Calculated from recorded workspace data · Review before taking action</small></article>)}</div>
    </>}
  </div>;
}
