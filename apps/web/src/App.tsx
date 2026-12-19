import { lazy, Suspense, useEffect, useState } from "react";
import AuthScreen from "./AuthScreen";
import WorkspaceSetup from "./WorkspaceSetup";
import { authClient, getAuthToken } from "./auth-client";
import { Activity, ArrowUpRight, BrainCircuit, CalendarDays, ChartNoAxesCombined, Command, Gauge, LayoutDashboard, Megaphone, Sparkles, Target, Users, Zap, Settings as SettingsIcon, CreditCard } from "lucide-react";
import { buildChartSummary } from "./chart-data.mjs";
import type { ChartSummary } from "./chart-data.mjs";
import { AutomationsPanel, GrowthInsightsPanel } from "./AutomationModules";
import { DemoBillingPanel } from "./DemoBillingPanel";
import { TeamManagementPanel } from "./TeamManagementPanel";
import { InvitationAcceptance } from "./InvitationAcceptance";
const CopilotCharts = lazy(() => import("./CopilotCharts"));

const metrics = [
  { label: "Gross revenue", value: "?", change: "Awaiting records", icon: Gauge },
  { label: "Qualified leads", value: "?", change: "Awaiting records", icon: Target },
  { label: "Conversion rate", value: "?", change: "Awaiting records", icon: Activity },
  { label: "Campaign spend", value: "?", change: "Awaiting records", icon: Megaphone },
];
const nav = [
  ["Overview", LayoutDashboard], ["Lead intelligence", Users], ["Marketing studio", Megaphone],
  ["Content planner", CalendarDays], ["Automations", Zap], ["Analytics", ChartNoAxesCombined], ["Plans & billing", CreditCard], ["Team & permissions", Users], ["Workspace settings", SettingsIcon],
] as const;

export default function App() {
  const session = authClient.useSession() as unknown as { data: { user: { id: string; name: string; email: string } } | null; isPending: boolean };
  const [active, setActive] = useState("Overview");
  const [inviteToken, setInviteToken] = useState(() => new URLSearchParams(window.location.search).get("invite"));
  const [organizations, setOrganizations] = useState<{ id: string; name: string; slug: string; currency?: string; role: string }[] | null>(null);
  const [rangeDays, setRangeDays] = useState(30);
  const [overview, setOverview] = useState<{has_data:boolean; demo_data?:boolean; currency?:string; revenue:number; spend:number; visitors:number; conversions:number; conversion_rate:number; leads:number; qualified_leads:number; recorded_days:number} | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [reportMessage, setReportMessage] = useState("");
  useEffect(() => {
    if (!session.data) {
      setOrganizations(null);
      return;
    }
    let cancelled = false;
    async function loadOrganizations() {
      try {
        const token = await getAuthToken();
        if (!token) throw new Error("No active session token");
        const response = await fetch((import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") + "/api/v1/organizations", {
          headers: { Authorization: "Bearer " + token },
        });
        if (!response.ok) throw new Error("Unable to load workspaces");
        const data = await response.json();
        if (!cancelled) setOrganizations(data);
      } catch {
        if (!cancelled) setOrganizations([]);
      }
    }
    void loadOrganizations();
    return () => { cancelled = true; };
  }, [session.data?.user.id]);
  useEffect(() => {
    if (!session.data || !organizations?.[0]?.id) { setOverview(null); return; }
    let cancelled = false;
    async function loadOverview() {
      try {
        const token = await getAuthToken();
        const response = await fetch((import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") + "/api/v1/organizations/" + organizations![0].id + "/overview?days=" + rangeDays, {
          headers: { Authorization: "Bearer " + token },
        });
        if (!response.ok) throw new Error("Analytics request failed");
        const data = await response.json();
        if (!cancelled) setOverview(data);
      } catch { if (!cancelled) setOverview(null); }
    }
    void loadOverview();
    return () => { cancelled = true; };
  }, [session.data?.user.id, organizations?.[0]?.id, rangeDays]);
  const liveMetrics = overview?.has_data ? [
    { label: "Gross revenue", value: new Intl.NumberFormat("en-US",{style:"currency",currency:overview.currency || "USD",maximumFractionDigits:0}).format(overview.revenue), change: "Live data", icon: Gauge },
    { label: "Qualified leads", value: overview.qualified_leads.toLocaleString(), change: overview.leads + " total leads", icon: Target },
    { label: "Conversion rate", value: overview.conversion_rate.toFixed(2) + "%", change: overview.conversions + " conversions", icon: Activity },
    { label: "Campaign spend", value: new Intl.NumberFormat("en-US",{style:"currency",currency:overview.currency || "USD",maximumFractionDigits:0}).format(overview.spend), change: overview.visitors.toLocaleString() + " visitors", icon: Megaphone },
  ] : metrics;
  function createReport() {
    const rows = [["Metric","Value"], ...liveMetrics.map(item => [item.label,item.value]), ["Data source",overview?.demo_data ? "Synthetic demo dataset in Neon PostgreSQL" : overview?.has_data ? "Neon PostgreSQL" : "No recorded data"], ["Range (days)",String(rangeDays)]];
    const csv = rows.map(row => row.map(value => '"' + String(value).replaceAll('"','""') + '"').join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
    const anchor = document.createElement("a"); anchor.href=url; anchor.download="nexus-iq-business-overview.csv"; anchor.click(); URL.revokeObjectURL(url);
    setReportMessage("Report exported as CSV.");
  }
  if (session.isPending) return <div className="auth-loading">Loading your secure workspace…</div>;
  if (!session.data) return <AuthScreen />;
  if (inviteToken) return <InvitationAcceptance token={inviteToken} onComplete={() => {
    window.history.replaceState({}, "", window.location.pathname);
    setInviteToken(null);
    window.location.reload();
  }} />;
  if (organizations === null) return <div className="auth-loading">Preparing your workspace…</div>;
  if (organizations.length === 0) return <WorkspaceSetup onCreated={organization => setOrganizations([organization])} />;
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="brand-icon"><Command size={19}/></span><span><b>NEXUS <i>IQ</i></b><small>BUSINESS INTELLIGENCE</small></span></div>
      <div className="workspace"><span className="workspace-logo">N</span><span><b>{organizations[0].name}</b><small>{organizations[0].role} workspace</small></span><span className="chevron">⌄</span></div>
      <small className="section-label">WORKSPACE</small>
      <nav>{nav.map(([label, Icon]) => <button key={label} className={active === label ? "nav active" : "nav"} onClick={() => setActive(label)}><Icon size={17}/>{label}</button>)}</nav>
      <small className="section-label intelligence">INTELLIGENCE</small>
      <button className={active === "NEXUS AI Copilot" ? "nav active" : "nav"} onClick={() => setActive("NEXUS AI Copilot")}><BrainCircuit size={17}/>NEXUS AI Copilot <Sparkles className="spark" size={14}/></button>
      <button className={active === "Growth insights" ? "nav active" : "nav"} onClick={() => setActive("Growth insights")}><Target size={17}/>Growth insights</button>
      <div className="sidebar-bottom"><div className="help"><Sparkles size={17}/><b>Your growth, in focus.</b><p>Turn scattered business data into clear next steps.</p></div><div className="user"><span>{session.data.user.name?.slice(0,2).toUpperCase() || "U"}</span><div><b>{session.data.user.name}</b><small>{session.data.user.email}</small></div><button className="signout" onClick={() => void authClient.signOut()} aria-label="Sign out">↗</button></div></div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="crumb">Workspace <span>/</span> <b>{active}</b></div><div className="top-actions"><label className="search">⌕ <input aria-label="Search dashboard" placeholder="Search anything..." value={searchTerm} onChange={event => setSearchTerm(event.target.value)} /><kbd>⌘ K</kbd></label><span className="avatar">{session.data.user.name?.split(" ").map(part=>part[0]).join("").slice(0,2).toUpperCase() || "U"}</span></div></header>
      <section className="content">
        {active === "Overview" ? <>
        <div className="welcome"><div><div className="eyebrow"><span/> BUSINESS OVERVIEW · {overview?.demo_data ? "DEMO DATA ? SYNTHETIC SAMPLE RECORDS" : overview?.has_data ? "LIVE DATABASE DATA" : "NO RECORDED DATA"}</div><h1>Good evening, {session.data.user.name?.split(" ")[0] || "there"} <span>✦</span></h1><p>Here's what's happening across your business today.</p></div><div className="actions"><select aria-label="Analytics date range" className="secondary" value={rangeDays} onChange={event => setRangeDays(Number(event.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last 12 months</option></select><button className="primary" onClick={createReport}>＋ Create report</button></div></div>
        {reportMessage && <div className="notice" role="status">{reportMessage}</div>}
        <div className="notice"><Sparkles size={16}/><b>{overview?.demo_data ? "Demo dataset ? synthetic records" : overview?.has_data ? "Live workspace" : "Workspace needs data"}</b><span>{overview?.demo_data ? "These clearly labelled Sri Lankan sample records are stored in this demo workspace only. They are not real customer or financial records." : overview?.has_data ? "Metrics below are calculated from your organization records in Neon PostgreSQL." : "No business metrics have been recorded yet. Add records in Analytics, Lead intelligence or Marketing studio."}</span></div>
        <div className="section-head"><div><h2>Performance snapshot</h2><p>Your key business metrics at a glance.</p></div><button className="link" onClick={() => setActive("Analytics")}>View analytics <ArrowUpRight size={14}/></button></div>
        <div className="metrics">{liveMetrics.map(({label,value,change,icon:Icon})=><article className="metric" key={label}><div className="metric-top"><span>{label}</span><span className="metric-icon"><Icon size={17}/></span></div><strong>{value}</strong><div className="metric-foot"><b>{change}</b><span>{overview?.has_data ? "Current selected range" : "vs. previous period"}</span></div></article>)}</div>
        {!overview?.has_data && <div className="panel module-empty">No business records yet. Add leads, campaigns or daily metrics to populate this dashboard. Synthetic sample figures are intentionally not displayed.</div>}
        {overview?.has_data && <div className="panel module-empty">Live summary totals are shown above. Open Analytics for daily revenue trends and campaign performance for channel-level results.</div>}
        </> : (active === "Lead intelligence" || active === "Marketing studio")
          ? <><CRMModule active={active} organizationId={organizations[0].id} currency={organizations[0].currency || "LKR"} />{active === "Marketing studio" && <CampaignPerformancePanel organizationId={organizations[0].id} currency={organizations[0].currency || "LKR"} />}</>
          : active === "Content planner"
            ? <ContentPlanner organizationId={organizations[0].id} />
            : active === "Analytics"
              ? <AnalyticsModule organizationId={organizations[0].id} currency={organizations[0].currency || "LKR"} />
              : active === "NEXUS AI Copilot"
                ? <CopilotPanel organizationId={organizations[0].id} organizationName={organizations[0].name} role={organizations[0].role} currency={organizations[0].currency || "LKR"} />
                : active === "Team & permissions"
                  ? <TeamManagementPanel organizationId={organizations[0].id} role={organizations[0].role} />
                  : active === "Plans & billing"
                  ? <DemoBillingPanel organizationId={organizations[0].id} role={organizations[0].role} />
                  : active === "Workspace settings"
                  ? <WorkspaceSettings organization={organizations[0]} onUpdated={currency => setOrganizations(current => current?.map((item,index) => index===0 ? {...item,currency} : item) || [])} />
                  : active === "Automations"
                    ? <AutomationsPanel organizationId={organizations[0].id} />
                    : active === "Growth insights"
                      ? <GrowthInsightsPanel organizationId={organizations[0].id} currency={organizations[0].currency || "LKR"} />
                      : <ModulePage active={active} searchTerm={searchTerm} />}
        <footer><span>NEXUS IQ</span><span>Turn Business Data Into Intelligent Growth.</span><small>FOUNDATION BUILD · 0.1.0</small></footer>
      </section>
    </main>
  </div>;
}

type ModuleCard = { title: string; description: string; status: string };
const moduleContent: Record<string, { eyebrow: string; title: string; description: string; cards: ModuleCard[] }> = {
  "Lead intelligence": { eyebrow: "CUSTOMER RELATIONSHIP", title: "Lead intelligence", description: "Organize prospects, qualify opportunities and understand your pipeline.", cards: [
    {title:"Lead directory",description:"A searchable, tenant-scoped list of prospects and their contact details.",status:"Database connected"},
    {title:"Lead scoring",description:"Prioritize prospects using transparent score and qualification signals.",status:"Foundation ready"},
    {title:"Pipeline stages",description:"Track new, qualified, contacted, converted and lost leads.",status:"Foundation ready"}]},
  "Marketing studio": { eyebrow:"CAMPAIGN MANAGEMENT", title:"Marketing studio", description:"Plan campaigns and track spend against business outcomes.", cards:[
    {title:"Campaign directory",description:"Review campaign channels, budgets, dates and statuses.",status:"Database connected"},
    {title:"Budget tracking",description:"Compare campaign investment with recorded conversions and revenue.",status:"Planned"},
    {title:"Performance review",description:"Identify campaigns that deserve attention using measured results.",status:"Planned"}]},
  "Content planner": {eyebrow:"CONTENT OPERATIONS",title:"Content planner",description:"Coordinate upcoming content and keep publishing work organized.",cards:[
    {title:"Content calendar",description:"Plan content by channel, date and publication status.",status:"Planned"},
    {title:"Content drafts",description:"Keep campaign copy and creative tasks in one workspace.",status:"Planned"},
    {title:"Publishing workflow",description:"Move content from idea to review and publication.",status:"Planned"}]},
  "Automations": {eyebrow:"WORKFLOW OPERATIONS",title:"Automations",description:"Build repeatable workflows for routine business processes.",cards:[
    {title:"Workflow library",description:"A home for reusable business automation recipes.",status:"Planned"},
    {title:"Triggers and actions",description:"Define the events and actions that connect your workflows.",status:"Planned"},
    {title:"Run history",description:"Inspect workflow executions and troubleshoot failures.",status:"Planned"}]},
  "Analytics": {eyebrow:"BUSINESS PERFORMANCE",title:"Analytics",description:"Understand revenue, acquisition and conversion performance from your own data.",cards:[
    {title:"Performance overview",description:"Live totals are available when daily metrics and leads are recorded.",status:"Live data endpoint"},
    {title:"Conversion analysis",description:"Compare visitors, conversions and qualified leads over a selected range.",status:"Live data endpoint"},
    {title:"Export reports",description:"Download the current workspace summary as a CSV report from Overview.",status:"Available"}]},
  "NEXUS AI Copilot": {eyebrow:"ASSISTED INTELLIGENCE",title:"NEXUS AI Copilot",description:"Ask questions about recorded workspace performance and review evidence-backed recommendations.",cards:[]},
  "Growth insights": {eyebrow:"DECISION SUPPORT",title:"Growth insights",description:"Surface useful opportunities from measured business performance.",cards:[
    {title:"Growth signals",description:"Highlight meaningful changes in revenue, lead quality and conversion.",status:"Planned"},
    {title:"Opportunity review",description:"Explain the data behind each suggested opportunity.",status:"Planned"},
    {title:"Next best actions",description:"Prioritize practical experiments and follow-up actions.",status:"Planned"}]},
};
function ModulePage({active,searchTerm}:{active:string;searchTerm:string}) {
  const page = moduleContent[active] || moduleContent["Analytics"];
  const cards = page.cards.filter(card => (card.title+" "+card.description+" "+card.status).toLowerCase().includes(searchTerm.trim().toLowerCase()));
  return <div className="module-page">
    <div className="eyebrow"><span/> {page.eyebrow}</div>
    <h1>{page.title}</h1><p className="module-description">{page.description}</p>
    <div className="module-callout"><Sparkles size={17}/><div><b>Workspace module</b><span>This section is connected to your NEXUS IQ workspace. Features marked Planned are not yet active; no fake records are shown.</span></div></div>
    <div className="module-grid">{cards.map(card=><article className="panel module-card" key={card.title}><div className="module-card-icon"><Activity size={18}/></div><h3>{card.title}</h3><p>{card.description}</p><small>{card.status}</small></article>)}</div>
    {cards.length===0 && <div className="panel module-empty">No module items match “{searchTerm}”.</div>}
  </div>;
}



type LeadRecord = {id:string;full_name:string;email:string|null;company:string|null;source:string|null;status:string;score:number};
type CampaignRecord = {id:string;name:string;channel:string;status:string;budget:string;starts_at:string|null;ends_at:string|null};
function CRMModule({active,organizationId,currency}:{active:string;organizationId:string;currency:string}) {
  const isLeads = active === "Lead intelligence";
  const [leads,setLeads] = useState<LeadRecord[]>([]);
  const [campaigns,setCampaigns] = useState<CampaignRecord[]>([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const [name,setName] = useState("");
  const [email,setEmail] = useState("");
  const [company,setCompany] = useState("");
  const [channel,setChannel] = useState("email");
  const [budget,setBudget] = useState("0");
  const [busy,setBusy] = useState(false);
  const base = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") + "/api/v1/organizations/" + organizationId;
  async function request(path:string, options:RequestInit={}) {
    const token = await getAuthToken();
    if (!token) throw new Error("Your session expired. Sign in again.");
    const response = await fetch(base + path,{...options,headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json",...(options.headers||{})}});
    if (response.status === 204) return null;
    const body = await response.json().catch(()=>({detail:"Unexpected server response"}));
    if (!response.ok) throw new Error(body.detail || "Request failed");
    return body;
  }
  async function refresh() {
    setLoading(true); setError("");
    try {
      if (isLeads) { const result=await request("/leads?page=1&page_size=50"); setLeads(result.data); }
      else { const result=await request("/campaigns?page=1&page_size=50"); setCampaigns(result.data); }
    } catch(e) { setError(e instanceof Error ? e.message : "Unable to load records"); }
    finally { setLoading(false); }
  }
  useEffect(()=>{void refresh();},[organizationId,active]);
  async function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      if (isLeads) {
        await request("/leads",{method:"POST",body:JSON.stringify({full_name:name,email:email||null,company:company||null})});
        setName("");setEmail("");setCompany("");
      } else {
        await request("/campaigns",{method:"POST",body:JSON.stringify({name,channel,budget:Number(budget)})});
        setName("");setBudget("0");
      }
      setNotice(isLeads?"Lead created successfully.":"Campaign created successfully.");
      await refresh();
    } catch(e) { setError(e instanceof Error ? e.message : "Unable to save record"); }
    finally { setBusy(false); }
  }
  async function updateStatus(id:string,status:string) {
    try { await request((isLeads?"/leads/":"/campaigns/")+id,{method:"PATCH",body:JSON.stringify({status})}); await refresh(); }
    catch(e) { setError(e instanceof Error ? e.message : "Unable to update record"); }
  }
  async function remove(id:string) {
    if (!window.confirm("Delete this record? This cannot be undone.")) return;
    try { await request((isLeads?"/leads/":"/campaigns/")+id,{method:"DELETE"});setNotice("Record deleted.");await refresh(); }
    catch(e) { setError(e instanceof Error ? e.message : "Unable to delete record"); }
  }
  return <div className="module-page">
    <div className="eyebrow"><span/> {isLeads?"CUSTOMER RELATIONSHIP":"CAMPAIGN MANAGEMENT"}</div>
    <h1>{isLeads?"Lead intelligence":"Marketing studio"}</h1>
    <p className="module-description">{isLeads?"Create, qualify and manage your workspace leads.":"Create campaigns and manage their budgets and lifecycle."}</p>
    <form className="panel crm-form" onSubmit={submit}>
      <h3>{isLeads?"Add a lead":"Create a campaign"}</h3>
      <div className="crm-fields">
        <input required minLength={2} maxLength={160} placeholder={isLeads?"Full name":"Campaign name"} value={name} onChange={e=>setName(e.target.value)}/>
        {isLeads ? <>
          <input type="email" placeholder="Email address (optional)" value={email} onChange={e=>setEmail(e.target.value)}/>
          <input placeholder="Company (optional)" value={company} onChange={e=>setCompany(e.target.value)}/>
        </> : <>
          <select value={channel} onChange={e=>setChannel(e.target.value)}><option value="email">Email</option><option value="social">Social</option><option value="search">Search</option><option value="display">Display</option><option value="referral">Referral</option></select>
          <input type="number" min="0" step="0.01" value={budget} onChange={e=>setBudget(e.target.value)} aria-label="Campaign budget"/>
        </>}
        <button className="primary" disabled={busy}>{busy?"Saving…":isLeads?"＋ Add lead":"＋ Create campaign"}</button>
      </div>
    </form>
    {error && <div className="crm-error" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    <div className="section-head"><div><h2>{isLeads?"Workspace leads":"Workspace campaigns"}</h2><p>{isLeads?"Manage prospect records and qualification status.":"Track channel, budget and campaign status."}</p></div><button className="link" onClick={()=>void refresh()}>↻ Refresh</button></div>
    {loading ? <div className="panel module-empty">Loading records…</div> : isLeads ? <div className="panel crm-list">
      {leads.length===0 ? <div className="module-empty">No leads yet. Add your first lead above.</div> : leads.map(lead=><div className="crm-row" key={lead.id}><div className="crm-avatar">{lead.full_name.slice(0,1).toUpperCase()}</div><div className="crm-primary"><b>{lead.full_name}</b><small>{[lead.email,lead.company].filter(Boolean).join(" · ")||"No contact details"}</small></div><span className="crm-score">Score {lead.score}</span><select aria-label={"Status for "+lead.full_name} value={lead.status} onChange={e=>void updateStatus(lead.id,e.target.value)}>{["new","qualified","contacted","converted","lost"].map(x=><option key={x}>{x}</option>)}</select><button className="crm-delete" onClick={()=>void remove(lead.id)}>Delete</button></div>)}
    </div> : <div className="panel crm-list">
      {campaigns.length===0 ? <div className="module-empty">No campaigns yet. Create your first campaign above.</div> : campaigns.map(campaign=><div className="crm-row" key={campaign.id}><div className="crm-avatar"><Megaphone size={16}/></div><div className="crm-primary"><b>{campaign.name}</b><small>{campaign.channel} · Budget {new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:2}).format(Number(campaign.budget))}</small></div><select aria-label={"Status for "+campaign.name} value={campaign.status} onChange={e=>void updateStatus(campaign.id,e.target.value)}>{["draft","scheduled","active","paused","completed"].map(x=><option key={x}>{x}</option>)}</select><button className="crm-delete" onClick={()=>void remove(campaign.id)}>Delete</button></div>)}
    </div>}
  </div>;
}


type ContentRecord = {id:string;title:string;body:string|null;channel:string;status:string;scheduled_for:string|null;published_at:string|null};
type MetricPoint = {date:string;revenue:number;spend:number;visitors:number;conversions:number};
function useWorkspaceApi(organizationId:string) {
  const base=(import.meta.env.VITE_API_BASE_URL || "http://localhost:8000")+"/api/v1/organizations/"+organizationId;
  async function request(path:string,options:RequestInit={}) {
    const token=await getAuthToken();
    if(!token) throw new Error("Your session expired. Please sign in again.");
    const response=await fetch(base+path,{...options,headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json",...(options.headers||{})}});
    if(response.status===204)return null;
    const data=await response.json().catch(()=>({detail:"Unexpected server response"}));
    if(!response.ok)throw new Error(data.detail||"Request failed");
    return data;
  }
  return request;
}
function ContentPlanner({organizationId}:{organizationId:string}) {
  const request=useWorkspaceApi(organizationId);
  const [items,setItems]=useState<ContentRecord[]>([]);
  const [title,setTitle]=useState("");
  const [body,setBody]=useState("");
  const [channel,setChannel]=useState("linkedin");
  const [scheduled,setScheduled]=useState("");
  const [status,setStatus]=useState("idea");
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  async function refresh() {
    setLoading(true);setError("");
    try { const result=await request("/content?page=1&page_size=100");setItems(result.data); }
    catch(e){setError(e instanceof Error?e.message:"Unable to load content");}
    finally{setLoading(false);}
  }
  useEffect(()=>{void refresh();},[organizationId]);
  async function create(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try {
      await request("/content",{method:"POST",body:JSON.stringify({title,body:body||null,channel,status,scheduled_for:scheduled?new Date(scheduled).toISOString():null})});
      setTitle("");setBody("");setScheduled("");setStatus("idea");setNotice("Content item created.");await refresh();
    } catch(e){setError(e instanceof Error?e.message:"Unable to create content");}
    finally{setBusy(false);}
  }
  async function update(id:string,nextStatus:string) {
    try {await request("/content/"+id,{method:"PATCH",body:JSON.stringify({status:nextStatus})});await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Unable to update content");}
  }
  async function remove(id:string) {
    if(!window.confirm("Delete this content item?"))return;
    try {await request("/content/"+id,{method:"DELETE"});setNotice("Content item deleted.");await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Unable to delete content");}
  }
  return <div className="module-page">
    <div className="eyebrow"><span/> CONTENT OPERATIONS</div><h1>Content planner</h1>
    <p className="module-description">Plan posts and publishing tasks across your channels.</p>
    <form className="panel crm-form" onSubmit={create}>
      <h3>Plan content</h3>
      <div className="planner-fields">
        <input required minLength={2} maxLength={180} placeholder="Content title" value={title} onChange={e=>setTitle(e.target.value)}/>
        <select value={channel} onChange={e=>setChannel(e.target.value)}><option value="linkedin">LinkedIn</option><option value="instagram">Instagram</option><option value="facebook">Facebook</option><option value="x">X</option><option value="blog">Blog</option><option value="email">Email</option></select>
        <select value={status} onChange={e=>setStatus(e.target.value)}><option value="idea">Idea</option><option value="draft">Draft</option><option value="review">Review</option><option value="scheduled">Scheduled</option></select>
        <input type="datetime-local" value={scheduled} onChange={e=>setScheduled(e.target.value)} aria-label="Schedule date and time"/>
        <textarea placeholder="Draft copy or notes (optional)" value={body} onChange={e=>setBody(e.target.value)} rows={3}/>
        <button className="primary" disabled={busy}>{busy?"Saving…":"＋ Add to calendar"}</button>
      </div>
    </form>
    {error&&<div className="crm-error" role="alert">{error}</div>}{notice&&<div className="notice" role="status">{notice}</div>}
    <div className="section-head"><div><h2>Publishing calendar</h2><p>{items.length} planned content item{items.length===1?"":"s"}</p></div><button className="link" onClick={()=>void refresh()}>↻ Refresh</button></div>
    {loading?<div className="panel module-empty">Loading calendar…</div>:<div className="panel crm-list">
      {items.length===0?<div className="module-empty">Your calendar is empty. Plan your first post above.</div>:items.map(item=><article className="content-row" key={item.id}>
        <div className="content-date">{item.scheduled_for?new Date(item.scheduled_for).toLocaleDateString(undefined,{day:"2-digit",month:"short"}):"NO DATE"}</div>
        <div className="crm-primary"><b>{item.title}</b><small>{item.channel.toUpperCase()} · {item.scheduled_for?new Date(item.scheduled_for).toLocaleString():"Unscheduled"}</small>{item.body&&<p>{item.body}</p>}</div>
        <select aria-label={"Status for "+item.title} value={item.status} onChange={e=>void update(item.id,e.target.value)}>{["idea","draft","review","scheduled","published","cancelled"].map(x=><option key={x}>{x}</option>)}</select>
        <button className="crm-delete" onClick={()=>void remove(item.id)}>Delete</button>
      </article>)}
    </div>}
  </div>;
}
function AnalyticsModule({organizationId,currency}:{organizationId:string;currency:string}) {
  const request=useWorkspaceApi(organizationId);
  const [points,setPoints]=useState<MetricPoint[]>([]);
  const [days,setDays]=useState(30);
  const [metricDate,setMetricDate]=useState(new Date().toISOString().slice(0,10));
  const [revenue,setRevenue]=useState("0");const [spend,setSpend]=useState("0");
  const [visitors,setVisitors]=useState("0");const [conversions,setConversions]=useState("0");
  const [loading,setLoading]=useState(true);const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");const [notice,setNotice]=useState("");
  async function refresh() {
    setLoading(true);setError("");
    try {const result=await request("/analytics/series?days="+days);setPoints(result.data);}
    catch(e){setError(e instanceof Error?e.message:"Unable to load analytics");}
    finally{setLoading(false);}
  }
  useEffect(()=>{void refresh();},[organizationId,days]);
  async function save(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try {
      await request("/metrics/daily",{method:"PUT",body:JSON.stringify({metric_date:metricDate,revenue:Number(revenue),spend:Number(spend),visitors:Number(visitors),conversions:Number(conversions)})});
      setNotice("Daily metrics saved to Neon PostgreSQL.");await refresh();
    } catch(e){setError(e instanceof Error?e.message:"Unable to save metrics");}
    finally{setBusy(false);}
  }
  const maxRevenue=Math.max(1,...points.map(p=>p.revenue));
  const totalRevenue=points.reduce((a,p)=>a+p.revenue,0);
  const totalSpend=points.reduce((a,p)=>a+p.spend,0);
  const totalVisitors=points.reduce((a,p)=>a+p.visitors,0);
  const totalConversions=points.reduce((a,p)=>a+p.conversions,0);
  return <div className="module-page">
    <div className="eyebrow"><span/> BUSINESS PERFORMANCE</div><h1>Analytics</h1>
    <p className="module-description">Record daily business metrics and explore your actual performance data.</p>
    <form className="panel crm-form" onSubmit={save}>
      <h3>Record daily metrics</h3><div className="metric-entry">
        <label>Date<input type="date" required value={metricDate} onChange={e=>setMetricDate(e.target.value)}/></label>
        <label>Revenue<input type="number" min="0" step="0.01" required value={revenue} onChange={e=>setRevenue(e.target.value)}/></label>
        <label>Campaign spend<input type="number" min="0" step="0.01" required value={spend} onChange={e=>setSpend(e.target.value)}/></label>
        <label>Visitors<input type="number" min="0" step="1" required value={visitors} onChange={e=>setVisitors(e.target.value)}/></label>
        <label>Conversions<input type="number" min="0" step="1" required value={conversions} onChange={e=>setConversions(e.target.value)}/></label>
        <button className="primary" disabled={busy}>{busy?"Saving…":"Save daily metrics"}</button>
      </div>
    </form>
    {error&&<div className="crm-error" role="alert">{error}</div>}{notice&&<div className="notice" role="status">{notice}</div>}
    <div className="section-head"><div><h2>Performance trends</h2><p>Daily records from your workspace database.</p></div><select className="secondary" value={days} onChange={e=>setDays(Number(e.target.value))}><option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>12 months</option></select></div>
    <div className="metrics analytics-metrics">
      {[["Revenue",totalRevenue.toLocaleString(undefined,{style:"currency",currency})],["Spend",totalSpend.toLocaleString(undefined,{style:"currency",currency})],["Visitors",totalVisitors.toLocaleString()],["Conversions",totalConversions.toLocaleString()]].map(([label,value])=><article className="metric" key={label}><div className="metric-top"><span>{label}</span></div><strong>{value}</strong></article>)}
    </div>
    <div className="panel analytics-chart"><div className="panel-head"><div><h3>Daily revenue</h3><p>Revenue recorded for each date in the selected range.</p></div></div>
      {loading?<div className="module-empty">Loading analytics…</div>:points.every(p=>p.revenue===0)?<div className="module-empty">No revenue records for this range yet. Add daily metrics above to populate this chart.</div>:<div className="series-bars">{points.map(p=><div className="series-bar-wrap" key={p.date} title={p.date+": "+p.revenue.toLocaleString()}><div className="series-bar" style={{height:Math.max(2,p.revenue/maxRevenue*100)+"%"}}/><small>{new Date(p.date+"T00:00:00").toLocaleDateString(undefined,{day:"numeric",month:"short"})}</small></div>)}</div>}
    </div>
  </div>;
}


type CampaignPerf = {id:string;name:string;channel:string;spend:number;impressions:number;clicks:number;conversions:number;revenue:number;click_through_rate:number;conversion_rate:number;return_on_ad_spend:number|null};
function CampaignPerformancePanel({organizationId,currency}:{organizationId:string;currency:string}) {
  const request=useWorkspaceApi(organizationId);
  const [campaigns,setCampaigns]=useState<CampaignRecord[]>([]);
  const [rows,setRows]=useState<CampaignPerf[]>([]);
  const [campaignId,setCampaignId]=useState("");
  const [metricDate,setMetricDate]=useState(new Date().toISOString().slice(0,10));
  const [spend,setSpend]=useState("0");const [impressions,setImpressions]=useState("0");
  const [clicks,setClicks]=useState("0");const [conversions,setConversions]=useState("0");const [revenue,setRevenue]=useState("0");
  const [error,setError]=useState("");const [busy,setBusy]=useState(false);
  async function refresh(){
    try{const [campaignResult,performance]=await Promise.all([request("/campaigns?page=1&page_size=100"),request("/campaigns/performance?days=30")]);setCampaigns(campaignResult.data);setRows(performance.data);if(!campaignId&&campaignResult.data[0])setCampaignId(campaignResult.data[0].id);}
    catch(e){setError(e instanceof Error?e.message:"Unable to load campaign performance");}
  }
  useEffect(()=>{void refresh();},[organizationId]);
  async function save(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();if(!campaignId)return;setBusy(true);setError("");
    try{await request("/campaigns/"+campaignId+"/metrics",{method:"PUT",body:JSON.stringify({metric_date:metricDate,spend:Number(spend),impressions:Number(impressions),clicks:Number(clicks),conversions:Number(conversions),revenue:Number(revenue)})});await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Unable to save campaign metrics");}
    finally{setBusy(false);}
  }
  return <section className="campaign-performance">
    <div className="section-head"><div><h2>Campaign performance</h2><p>Record actual campaign outcomes and compare return on spend.</p></div><button className="link" onClick={()=>void refresh()}>↻ Refresh</button></div>
    {error&&<div className="crm-error" role="alert">{error}</div>}
    <form className="panel crm-form" onSubmit={save}><h3>Record campaign results</h3>
      {campaigns.length===0?<div className="module-empty">Create a campaign before recording its results.</div>:<div className="metric-entry campaign-entry">
        <label>Campaign<select required value={campaignId} onChange={e=>setCampaignId(e.target.value)}>{campaigns.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label>Date<input type="date" required value={metricDate} onChange={e=>setMetricDate(e.target.value)}/></label>
        <label>Spend<input type="number" min="0" step="0.01" value={spend} onChange={e=>setSpend(e.target.value)}/></label>
        <label>Impressions<input type="number" min="0" step="1" value={impressions} onChange={e=>setImpressions(e.target.value)}/></label>
        <label>Clicks<input type="number" min="0" step="1" value={clicks} onChange={e=>setClicks(e.target.value)}/></label>
        <label>Conversions<input type="number" min="0" step="1" value={conversions} onChange={e=>setConversions(e.target.value)}/></label>
        <label>Revenue<input type="number" min="0" step="0.01" value={revenue} onChange={e=>setRevenue(e.target.value)}/></label>
        <button className="primary" disabled={busy}>{busy?"Saving…":"Save results"}</button>
      </div>}
    </form>
    <div className="panel crm-list">{rows.length===0?<div className="module-empty">No campaign performance records yet.</div>:rows.map(row=><div className="campaign-performance-row" key={row.id}>
      <div className="crm-primary"><b>{row.name}</b><small>{row.channel} · {row.impressions.toLocaleString()} impressions · {row.clicks.toLocaleString()} clicks</small></div>
      <span>Spend {new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:0}).format(row.spend)}</span><span>Revenue {new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:0}).format(row.revenue)}</span><span>CTR {row.click_through_rate}%</span><span>Conv. {row.conversion_rate}%</span><span>ROAS {row.return_on_ad_spend===null?"—":row.return_on_ad_spend+"×"}</span>
    </div>)}</div>
  </section>;
}



type CopilotMessage = {role:"user"|"assistant";content:string;createdAt:string;demoData?:boolean;chartData?:ChartSummary;recommendations?:{title:string;reason:string;action:string;approval_required:boolean}[];sources?:string[]};
function CopilotPanel({organizationId,organizationName,role,currency}:{organizationId:string;organizationName:string;role:string;currency:string}) {
  const [question,setQuestion]=useState("");
  const [messages,setMessages]=useState<CopilotMessage[]>([]);
  const [days,setDays]=useState(30);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [demoSeeded,setDemoSeeded]=useState(false);
  const [seedBusy,setSeedBusy]=useState(false);
  const [seedNotice,setSeedNotice]=useState("");
  const canSeedDemo=role==="owner" && organizationName.toLowerCase().includes("demo");
  useEffect(()=>{let cancelled=false; (async()=>{try{const token=await getAuthToken();const base=import.meta.env.VITE_API_BASE_URL||"http://localhost:8000";const response=await fetch(base+"/api/v1/organizations/"+organizationId+"/overview?days=30",{headers:{Authorization:"Bearer "+token}});if(response.ok){const data=await response.json();if(!cancelled)setDemoSeeded(Boolean(data.demo_data));}}catch{/* The normal Copilot request will surface API errors. */}})();return()=>{cancelled=true;};},[organizationId]);
  async function ask(value=question) {
    const prompt=value.trim();
    if(prompt.length<3||busy)return;
    setMessages(previous=>[...previous,{role:"user",content:prompt,createdAt:new Date().toISOString()}]);
    setQuestion("");setBusy(true);setError("");
    try {
      const token=await getAuthToken();
      if(!token)throw new Error("Your session expired. Please sign in again.");
      const base=import.meta.env.VITE_API_BASE_URL||"http://localhost:8000";
      const response=await fetch(base+"/api/v1/organizations/"+organizationId+"/copilot/ask?days="+days,{
        method:"POST",headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json"},
        body:JSON.stringify({question:prompt})
      });
      const data=await response.json().catch(()=>({detail:"Unexpected server response"}));
      if(!response.ok)throw new Error(data.detail||"Copilot request failed");
      const [dailyResult,campaignResult]=await Promise.all([
        fetch(base+"/api/v1/organizations/"+organizationId+"/analytics/series?days="+days,{headers:{Authorization:"Bearer "+token}}),
        fetch(base+"/api/v1/organizations/"+organizationId+"/campaigns/performance?days="+days,{headers:{Authorization:"Bearer "+token}}),
      ]);
      let chartData:ChartSummary|undefined;
      if(dailyResult.ok&&campaignResult.ok){const [daily,campaigns]=await Promise.all([dailyResult.json(),campaignResult.json()]);chartData=buildChartSummary(daily.data,campaigns.data);}
      setMessages(previous=>[...previous,{role:"assistant",content:data.answer,createdAt:new Date().toISOString(),demoData:Boolean(data.demo_data),chartData,recommendations:data.recommendations,sources:data.sources}]);
    } catch(e){setError(e instanceof Error?e.message:"Unable to contact NEXUS IQ Copilot");}
    finally{setBusy(false);}
  }
  async function loadDemoData(){if(seedBusy||demoSeeded)return;setSeedBusy(true);setError("");setSeedNotice("");try{const token=await getAuthToken();if(!token)throw new Error("Your session expired. Please sign in again.");const base=import.meta.env.VITE_API_BASE_URL||"http://localhost:8000";const response=await fetch(base+"/api/v1/organizations/"+organizationId+"/demo-data/seed",{method:"POST",headers:{Authorization:"Bearer "+token}});const data=await response.json().catch(()=>({detail:"Unexpected server response"}));if(!response.ok)throw new Error(data.detail||"Unable to load demo data");setDemoSeeded(true);setSeedNotice(data.status==="already_seeded"?"The demo dataset is already installed.":"Added 90 days of sample metrics, 48 leads, 4 campaigns and 120 campaign result records.");}catch(e){setError(e instanceof Error?e.message:"Unable to load demo data");}finally{setSeedBusy(false);}}
  const suggestions=["How much revenue did we make?","What should we improve?","How are our leads performing?","Which campaign is performing best?"];
  return <div className="module-page copilot-page">
    <div className="eyebrow"><span/> NEXUS INTELLIGENCE ENGINE</div>
    <div className="copilot-heading"><div><h1>NEXUS AI Copilot <Sparkles size={23}/></h1><p className="module-description">Ask about your workspace. Answers use authorized records and clearly identify missing data.</p></div><select className="secondary" value={days} onChange={e=>setDays(Number(e.target.value))}><option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>12 months</option></select></div>
    <div className="copilot-status"><span className="status-dot"/> Workspace data connected <span className="copilot-status-separator">|</span> Recommendations require your approval</div>
    {canSeedDemo && <div className="copilot-demo-seed"><div><b>Demo workspace data</b><p>{demoSeeded?"Synthetic sample records are installed and labelled throughout the dashboard.":"Load a complete, clearly labelled Sri Lankan sample dataset to explore Copilot and analytics."}</p>{seedNotice&&<small role="status">{seedNotice}</small>}</div><button className="secondary" type="button" disabled={seedBusy||demoSeeded} onClick={()=>void loadDemoData()}>{seedBusy?"Loading sample data…":demoSeeded?"Sample data loaded":"+ Load demo data"}</button></div>}
    <div className="panel copilot-chat" aria-live="polite">
{messages.length===0?<div className="copilot-welcome"><span className="copilot-orb"><BrainCircuit size={28}/></span><h2>Let's understand your business.</h2><p>Ask a question about revenue, leads, conversions or campaign results.</p><div className="copilot-suggestions">{suggestions.map(s=><button key={s} onClick={()=>void ask(s)}>{s}<ArrowUpRight size={13}/></button>)}</div></div>:<div className="copilot-messages">{messages.map((message,index)=><article className={"copilot-message "+message.role} key={index}><div className="copilot-message-avatar">{message.role==="assistant"?<Sparkles size={15}/>:<Users size={15}/>}</div><div className="copilot-message-body"><div className="copilot-message-meta"><small>{message.role==="assistant"?"NEXUS IQ COPILOT":"YOU"}</small><time dateTime={message.createdAt}>{new Intl.DateTimeFormat(undefined,{hour:"numeric",minute:"2-digit"}).format(new Date(message.createdAt))}</time></div>{message.role==="assistant"&&message.demoData&&<span className="demo-data-tag">SYNTHETIC DEMO DATA ? {currency}</span>}{message.role==="assistant"&&/LKR\s?[\d,]+(?:\.\d{2})?/i.test(message.content)&&<div className="copilot-kpi"><small>REVENUE REPORTED</small><strong>{message.content.match(/LKR\s?[\d,]+(?:\.\d{2})?/i)?.[0]}</strong><span>Based on the selected reporting period</span></div>}<p>{message.content}</p>{message.role==="assistant"&&message.chartData&&<Suspense fallback={<div className="copilot-chart-empty">Loading interactive charts…</div>}><CopilotCharts data={message.chartData} currency={currency}/></Suspense>}{message.sources&&message.sources.length>0&&<div className="copilot-sources">Sources: {message.sources.map(x=>x.replaceAll("_"," ")).join(" / ")}</div>}{message.recommendations&&message.recommendations.length>0&&<div className="copilot-recommendations"><b>Recommended next steps</b>{message.recommendations.map((r,i)=><div className="copilot-recommendation" key={i}><strong>{r.title}</strong><p>{r.reason}</p><small>{r.action}</small><span>Approval required</span></div>)}</div>}</div></article>)}{busy&&<div className="copilot-thinking"><span/> Analysing authorized workspace records...</div>}</div>}
      {error&&<div className="crm-error" role="alert">{error}</div>}
      <form className="copilot-composer" onSubmit={e=>{e.preventDefault();void ask();}}><input aria-label="Ask NEXUS IQ Copilot" value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about your business performance…" maxLength={1000}/><button className="primary" disabled={busy||question.trim().length<3}>{busy?"Thinking…":"Ask Copilot"} <ArrowUpRight size={15}/></button></form>
    </div>
    <p className="copilot-disclaimer">Insights are based on recorded workspace data, not forecasts. Recommendations are advisory only; Copilot never changes campaigns, budgets, leads or content.</p>
  </div>;
}



export function CopilotChartsStatic({data,currency}:{data:ChartSummary;currency:string}) {
  const money=(value:number)=>new Intl.NumberFormat(undefined,{style:"currency",currency,maximumFractionDigits:0}).format(value);
  const daily=data.daily;
  const maxDaily=Math.max(1,...daily.map(point=>point.revenue));
  const chartPoints=daily.map((point,index)=>`${daily.length<2?50:index/(daily.length-1)*560},${150-(point.revenue/maxDaily)*130}`).join(" ");
  const maxCampaign=Math.max(1,...data.campaigns.flatMap(row=>[row.revenue,row.spend]));
  const campaignRows=data.campaigns.slice(0,5);
  return <section className="copilot-visuals" aria-label="Business performance charts">
    <div className="copilot-visuals-heading"><div><b>Performance visuals</b><span>Live workspace records for this question's reporting window</span></div><span className="copilot-live-label">DATABASE</span></div>
    <div className="copilot-chart-grid">
      <article className="copilot-chart-card"><div className="copilot-chart-title"><div><b>Revenue trend</b><small>Daily revenue</small></div><strong>{money(data.totalRevenue)}</strong></div>
        {daily.some(point=>point.revenue>0)?<><svg className="copilot-line-chart" viewBox="0 0 560 170" role="img" aria-label="Daily revenue trend line chart"><line x1="0" y1="150" x2="560" y2="150"/><line x1="0" y1="85" x2="560" y2="85"/><line x1="0" y1="20" x2="560" y2="20"/><polyline points={chartPoints}/></svg><div className="copilot-chart-axis"><span>{daily[0]?.date}</span><span>{daily[daily.length-1]?.date}</span></div></>:<div className="copilot-chart-empty">No revenue records in this period.</div>}
      </article>
      <article className="copilot-chart-card"><div className="copilot-chart-title"><div><b>Campaign comparison</b><small>Revenue versus spend</small></div><span className="copilot-legend"><i/> Revenue <i/> Spend</span></div>
        {campaignRows.length? <div className="copilot-campaign-bars">{campaignRows.map(row=><div className="copilot-campaign-bar-row" key={row.id}><div className="copilot-campaign-bar-label"><b>{row.name}</b><small>{row.channel} · {row.roas===null?"ROAS n/a":row.roas.toFixed(2)+"× ROAS"}</small></div><div className="copilot-bar-pair"><div className="copilot-bar-track"><i className="revenue" style={{width:(row.revenue/maxCampaign*100)+"%"}}/></div><span>{money(row.revenue)}</span></div><div className="copilot-bar-pair"><div className="copilot-bar-track"><i className="spend" style={{width:(row.spend/maxCampaign*100)+"%"}}/></div><span>{money(row.spend)}</span></div></div>)}</div>:<div className="copilot-chart-empty">No campaign performance records in this period.</div>}
      </article>
    </div>
    {data.bestCampaign&&<div className="copilot-best-campaign"><span>TOP CAMPAIGN BY REVENUE</span><b>{data.bestCampaign.name}</b><strong>{money(data.bestCampaign.revenue)}</strong><small>{data.bestCampaign.roas===null?"ROAS unavailable because spend is zero":data.bestCampaign.roas.toFixed(2)+"× return on ad spend"}</small></div>}
  </section>;
}


function WorkspaceSettings({organization,onUpdated}:{organization:{id:string;name:string;role:string;currency?:string};onUpdated:(currency:string)=>void}) {
  const [currency,setCurrency]=useState(organization.currency || "LKR");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  async function save(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try {
      const token=await getAuthToken();
      if(!token)throw new Error("Your session expired. Please sign in again.");
      const response=await fetch((import.meta.env.VITE_API_BASE_URL || "http://localhost:8000")+"/api/v1/organizations/"+organization.id+"/settings",{
        method:"PATCH",
        headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json"},
        body:JSON.stringify({currency}),
      });
      const data=await response.json().catch(()=>({detail:"Unexpected server response"}));
      if(!response.ok)throw new Error(data.detail || "Unable to update workspace settings");
      onUpdated(data.currency);
      setNotice("Workspace currency updated. Analytics and Copilot will use "+data.currency+".");
    } catch(e) {setError(e instanceof Error?e.message:"Unable to update workspace settings");}
    finally {setBusy(false);}
  }
  return <div className="module-page">
    <div className="eyebrow"><span/> WORKSPACE ADMINISTRATION</div>
    <h1>Workspace settings</h1>
    <p className="module-description">Manage the regional settings used across reports and business intelligence.</p>
    <form className="panel crm-form" onSubmit={save}>
      <h3>Regional preferences</h3>
      <p>Workspace: <b>{organization.name}</b> ? Your role: <b>{organization.role}</b></p>
      <div className="crm-fields">
        <label>Reporting currency
          <select value={currency} onChange={event=>setCurrency(event.target.value)} disabled={organization.role!=="owner"&&organization.role!=="admin"}>
            <option value="LKR">LKR ? Sri Lankan Rupee</option>
            <option value="USD">USD ? US Dollar</option>
            <option value="GBP">GBP ? Pound Sterling</option>
            <option value="EUR">EUR ? Euro</option>
            <option value="INR">INR ? Indian Rupee</option>
            <option value="SGD">SGD ? Singapore Dollar</option>
            <option value="AED">AED ? UAE Dirham</option>
            <option value="AUD">AUD ? Australian Dollar</option>
            <option value="CAD">CAD ? Canadian Dollar</option>
          </select>
        </label>
        <button className="primary" disabled={busy|| (organization.role!=="owner"&&organization.role!=="admin")}>{busy?"Saving?":"Save preferences"}</button>
      </div>
      {organization.role!=="owner"&&organization.role!=="admin"&&<p>Only workspace owners and admins can change these settings.</p>}
      {error&&<div className="crm-error" role="alert">{error}</div>}
      {notice&&<div className="notice" role="status">{notice}</div>}
    </form>
  </div>;
}
