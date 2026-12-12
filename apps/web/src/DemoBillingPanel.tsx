import { useEffect, useState } from "react";
import { Check, CreditCard, ShieldCheck, Sparkles } from "lucide-react";
import { getAuthToken } from "./auth-client";

const plans = [
  { id: "starter", name: "Starter", price: 0, description: "Explore the essentials for a small team.", features: ["Up to 100 leads", "Up to 10 campaigns", "Up to 3 automations", "Up to 2 workspace members", "Basic analytics"] },
  { id: "growth", name: "Growth", price: 4900, description: "More insight and automation for growing teams.", features: ["Up to 1,000 leads", "Up to 50 campaigns", "Up to 25 automations", "Up to 10 workspace members", "Growth insights", "Advanced campaign reporting"] },
  { id: "scale", name: "Scale", price: 12900, description: "More control for teams operating at scale.", features: ["Unlimited leads", "Unlimited campaigns", "Unlimited automations", "Unlimited workspace members", "Growth insights", "Unlimited resource quotas"] },
];

type Subscription = {
  plan_id: string;
  plan_name: string;
  monthly_price_lkr: number;
  status: "active" | "cancelled";
  demo_mode: true;
  updated_at: string | null;
};

type Entitlements = {
  plan_id: string;
  subscribed_plan_id: string;
  effective_plan_id: string;
  subscription_status: "active" | "cancelled";
  limits: { leads: number | null; campaigns: number | null; automations: number | null; members: number | null };
  usage: { leads: number; campaigns: number; automations: number; members: number };
  remaining: { leads: number | null; campaigns: number | null; automations: number | null; members: number | null };
  features: { growth_insights: boolean; advanced_exports: boolean };
};

export function DemoBillingPanel({ organizationId, role }: { organizationId: string; role: string }) {
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [entitlements, setEntitlements] = useState<Entitlements | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [confirmPlan, setConfirmPlan] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canManage = role === "owner" || role === "admin";
  const base = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") +
    "/api/v1/organizations/" + organizationId + "/billing";
  const selected = plans.find(item => item.id === subscription?.plan_id) || plans[0];
  const money = (value: number) => new Intl.NumberFormat("en-LK", {
    style: "currency", currency: "LKR", maximumFractionDigits: 0,
  }).format(value);

  async function request(path = "", options: RequestInit = {}) {
    const token = await getAuthToken();
    if (!token) throw new Error("Your session expired. Please sign in again.");
    const response = await fetch(base + path, {
      ...options,
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });
    const data = await response.json().catch(() => ({ detail: "Unexpected server response" }));
    if (!response.ok) throw new Error(data.detail || "Unable to update demo subscription");
    return data;
  }

  async function refreshEntitlements() {
    const data = await request("/entitlements");
    setEntitlements(data as Entitlements);
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setError("");
      try {
        const [subscriptionData, entitlementData] = await Promise.all([
          request(), request("/entitlements"),
        ]);
        if (!cancelled) {
          setSubscription(subscriptionData as Subscription);
          setEntitlements(entitlementData as Entitlements);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Unable to load workspace subscription");
      }
    })();
    return () => { cancelled = true; };
  }, [organizationId]);

  async function changePlan() {
    if (!confirmPlan || busy || !canManage) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const data = await request("/plan", {
        method: "PUT", body: JSON.stringify({ plan_id: confirmPlan }),
      });
      setSubscription(data as Subscription);
      await refreshEntitlements();
      setNotice(data.plan_id === "starter"
        ? "Starter demo plan saved. Workspace limits updated."
        : data.plan_name + " demo plan saved. Workspace limits updated; no money was charged.");
      setConfirmPlan(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to change demo plan");
    } finally { setBusy(false); }
  }

  async function updateStatus(action: "cancel" | "reactivate") {
    if (busy || !canManage) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const data = await request("/" + action, { method: "POST" });
      setSubscription(data as Subscription);
      await refreshEntitlements();
      setNotice(action === "cancel"
        ? "Demo subscription cancelled. Starter limits now apply; no payment or refund was processed."
        : "Demo subscription reactivated. Its plan limits now apply.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to update demo subscription");
    } finally { setBusy(false); }
  }

  const resources: { key: keyof Entitlements["limits"]; label: string }[] = [
    { key: "leads", label: "Leads" },
    { key: "campaigns", label: "Campaigns" },
    { key: "automations", label: "Automations" },
    { key: "members", label: "Workspace members" },
  ];

  return <div className="module-page">
    <div className="eyebrow"><span/> SUBSCRIPTION MANAGEMENT · DEMO</div>
    <h1>Plans & billing</h1>
    <p className="module-description">Explore subscription tiers and the billing experience without connecting a payment gateway.</p>
    <div className="module-callout"><ShieldCheck size={18}/><div><b>Safe demo mode — no real payments</b><span>Subscription state and feature limits are saved to this workspace. No card details are collected, no invoices are issued, and no money is charged.</span></div></div>
    {error && <div className="crm-error" role="alert">{error}</div>}
    {!subscription || !entitlements ? <div className="panel module-empty">{error ? "The subscription could not be loaded. Retry by refreshing this page." : "Loading workspace subscription and entitlements…"}</div> : <>
      <div className="panel crm-form">
        <div className="section-head"><div><h2>Current subscription</h2><p>Your saved simulated workspace subscription.</p></div><span className={"workflow-status " + subscription.status}>{subscription.status}</span></div>
        <div className="metrics analytics-metrics">
          <article className="metric"><div className="metric-top"><span>Current plan</span></div><strong>{selected.name}</strong></article>
          <article className="metric"><div className="metric-top"><span>Illustrative price</span></div><strong>{money(selected.price)}<small> / month</small></strong></article>
          <article className="metric"><div className="metric-top"><span>Effective entitlements</span></div><strong>{plans.find(item => item.id === entitlements.effective_plan_id)?.name || "Starter"}</strong></article>
        </div>
        <p className="module-description">Demo billing period: monthly · Renewal and payment collection are not active in demo mode.</p>
        {canManage && subscription.status === "active" && subscription.plan_id !== "starter" && <button className="secondary" disabled={busy} onClick={() => void updateStatus("cancel")}>{busy ? "Saving…" : "Simulate cancellation"}</button>}
        {canManage && subscription.status === "cancelled" && <button className="secondary" disabled={busy} onClick={() => void updateStatus("reactivate")}>{busy ? "Saving…" : "Reactivate demo subscription"}</button>}
        {!canManage && <p className="module-description">Only workspace owners and admins can change the subscription.</p>}
        {notice && <div className="notice" role="status">{notice}</div>}
        {subscription.updated_at && <p className="module-description">Last saved: {new Date(subscription.updated_at).toLocaleString()}</p>}
      </div>
      <div className="section-head"><div><h2>Workspace usage & limits</h2><p>These quotas are enforced by the API when creating records.</p></div><span className="demo-data-tag">LIVE ENTITLEMENTS</span></div>
      <div className="metrics analytics-metrics">
        {resources.map(resource => {
          const limit = entitlements.limits[resource.key];
          const used = entitlements.usage[resource.key];
          const remaining = entitlements.remaining[resource.key];
          const percent = limit === null ? 0 : Math.min(100, (used / Math.max(limit, 1)) * 100);
          return <article className="metric" key={resource.key}>
            <div className="metric-top"><span>{resource.label}</span></div>
            <strong>{used.toLocaleString()} <small>/ {limit === null ? "Unlimited" : limit.toLocaleString()}</small></strong>
            <div className="metric-foot"><b>{remaining === null ? "No fixed limit" : remaining.toLocaleString() + " remaining"}</b><span>Current usage</span></div>
            {limit !== null && <div style={{height:6,background:"var(--surface-muted, #e8e8ee)",borderRadius:8,overflow:"hidden",marginTop:12}}><div style={{height:"100%",width:percent+"%",background:"var(--accent, #7565d8)",borderRadius:8}}/></div>}
          </article>;
        })}
      </div>
      <div className="panel crm-form">
        <h3>Included features</h3>
        <p><Check size={15}/> Growth insights: <b>{entitlements.features.growth_insights ? "Included" : "Upgrade to Growth"}</b></p>
      </div>
      <div className="section-head"><div><h2>Choose a plan</h2><p>Illustrative LKR pricing for the NEXUS IQ demo.</p></div><span className="demo-data-tag">DEMO PRICING</span></div>
      <div className="module-grid billing-plans">
        {plans.map(item => <article className="panel module-card" key={item.id}>
          <div className="module-card-icon"><CreditCard size={18}/></div>
          <h3>{item.name}</h3><p>{item.description}</p>
          <strong className="billing-price">{money(item.price)}<small> / month</small></strong>
          <ul className="billing-features">{item.features.map(feature => <li key={feature}><Check size={15}/>{feature}</li>)}</ul>
          <button className={subscription.plan_id === item.id && subscription.status === "active" ? "secondary" : "primary"}
            disabled={!canManage || busy || (subscription.plan_id === item.id && subscription.status === "active")}
            onClick={() => setConfirmPlan(item.id)}>
            {subscription.plan_id === item.id && subscription.status === "active" ? "Current plan" : item.price === 0 ? "Select Starter" : "Simulate upgrade"}
          </button>
        </article>)}
      </div>
    </>}
    <div className="module-callout"><Sparkles size={17}/><div><b>Demo subscription only</b><span>API-enforced quotas apply to new leads, campaigns and automations. Existing records are retained when a workspace downgrades; new creation is blocked until usage falls below the effective plan limit. This does not activate real paid billing.</span></div></div>
    {confirmPlan && <div className="panel crm-form" role="dialog" aria-modal="true" aria-labelledby="billing-confirm-title">
      <h3 id="billing-confirm-title">Confirm demo plan change</h3>
      <p>Switch to {plans.find(item => item.id === confirmPlan)?.name}? Workspace limits will change immediately. This is a simulation only. No payment will be taken.</p>
      <div className="crm-actions"><button className="primary" disabled={busy} onClick={() => void changePlan()}>{busy ? "Saving…" : "Confirm demo change"}</button><button className="secondary" disabled={busy} onClick={() => setConfirmPlan(null)}>Go back</button></div>
    </div>}
  </div>;
}
