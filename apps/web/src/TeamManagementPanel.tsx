import { useCallback, useEffect, useState } from "react";
import { getAuthToken } from "./auth-client";
import { UserPlus, Users, ShieldCheck, Trash2 } from "lucide-react";

type Member = { id: string; user_id: string; role: "owner" | "admin" | "analyst" | "member"; created_at: string; is_current_user?: boolean };
type TeamData = { data: Member[]; member_count: number; member_limit: number | null; plan_id: string };

export function TeamManagementPanel({ organizationId, role }: { organizationId: string; role: string }) {
  const [team, setTeam] = useState<TeamData | null>(null);
  const [userId, setUserId] = useState("");
  const [newRole, setNewRole] = useState<"member" | "analyst" | "admin">("member");
  const [pendingRoles, setPendingRoles] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const canManage = role === "owner" || role === "admin";
  const base = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") +
    "/api/v1/organizations/" + organizationId;

  const request = useCallback(async (path: string, options: RequestInit = {}) => {
    const token = await getAuthToken();
    if (!token) throw new Error("Your session expired. Please sign in again.");
    const response = await fetch(base + path, {
      ...options,
      headers: { Authorization: "Bearer " + token, "Content-Type": "application/json", ...(options.headers || {}) },
    });
    if (response.status === 204) return null;
    const data = await response.json().catch(() => ({ detail: "Unexpected server response" }));
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : data.detail?.message || "Team request failed");
    return data;
  }, [base]);

  const refresh = useCallback(async () => {
    setError("");
    try { setTeam(await request("/members") as TeamData); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to load workspace members"); }
  }, [request]);

  useEffect(() => { void refresh(); }, [refresh]);

  async function addMember(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManage || busy || !userId.trim()) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await request("/members", { method: "POST", body: JSON.stringify({ user_id: userId.trim(), role: newRole }) });
      setUserId(""); setNewRole("member");
      setNotice("Existing account added to the workspace.");
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to add member"); }
    finally { setBusy(false); }
  }

  async function saveRole(member: Member) {
    const roleValue = pendingRoles[member.id];
    if (!roleValue || roleValue === member.role || busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await request("/members/" + member.id, { method: "PATCH", body: JSON.stringify({ role: roleValue }) });
      setNotice("Member role updated."); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to update member role"); }
    finally { setBusy(false); }
  }

  async function removeMember(member: Member) {
    if (busy || !window.confirm("Remove this account from the workspace? Its personal account will not be deleted.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await request("/members/" + member.id, { method: "DELETE" });
      setNotice("Workspace access removed."); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to remove member"); }
    finally { setBusy(false); }
  }

  const atLimit = team?.member_limit !== null && team !== null && team.member_count >= team.member_limit;
  return <div className="module-page">
    <div className="eyebrow"><span/> WORKSPACE ADMINISTRATION</div>
    <h1>Team & permissions</h1>
    <p className="module-description">Manage workspace access and assign roles. Permissions are enforced by the API.</p>
    <div className="module-callout"><ShieldCheck size={18}/><div><b>Role-based access control</b><span>Owners and admins manage the team. Members can work with CRM and content. Analysts have read-only access to workspace data and analytics.</span></div></div>
    {error && <div className="crm-error" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    {team && <div className="metrics analytics-metrics">
      <article className="metric"><div className="metric-top"><span>Workspace members</span></div><strong>{team.member_count}{team.member_limit === null ? " / Unlimited" : " / " + team.member_limit}</strong><div className="metric-foot"><b>{team.plan_id.toUpperCase()} plan</b><span>Includes the owner</span></div></article>
      <article className="metric"><div className="metric-top"><span>Available seats</span></div><strong>{team.member_limit === null ? "Unlimited" : Math.max(0, team.member_limit - team.member_count)}</strong><div className="metric-foot"><b>Current capacity</b><span>Plan entitlement</span></div></article>
    </div>}
    {canManage && <form className="panel crm-form" onSubmit={addMember}>
      <h3><UserPlus size={17}/> Add an existing account</h3>
      <p className="module-description">Enter the account's authenticated user ID. The person must already have registered with NEXUS IQ.</p>
      <div className="planner-fields">
        <input required value={userId} onChange={e => setUserId(e.target.value)} placeholder="Existing NEXUS IQ user ID" maxLength={128}/>
        <select aria-label="New member role" value={newRole} onChange={e => setNewRole(e.target.value as "member" | "analyst" | "admin")}>
          <option value="member">Member — CRM and content</option>
          <option value="analyst">Analyst — read-only</option>
          {role === "owner" && <option value="admin">Admin — workspace management</option>}
        </select>
        <button className="primary" disabled={busy || !userId.trim() || atLimit}><UserPlus size={15}/>{busy ? "Saving…" : "Add member"}</button>
      </div>
      {atLimit && <p className="crm-error">This workspace has reached its member limit. Upgrade the plan to add more people.</p>}
    </form>}
    <div className="section-head"><div><h2>Workspace members</h2><p>{team ? team.member_count + " account(s) with access" : "Loading membership…"}</p></div><button className="link" onClick={() => void refresh()}>↻ Refresh</button></div>
    <div className="panel crm-list">
      {!team ? <div className="module-empty">Loading team members…</div> : team.data.map(member => {
        const isOwner = member.role === "owner";
        const canEditTarget = canManage && !isOwner && (role === "owner" || member.role !== "admin");
        return <article className="content-row" key={member.id}>
          <div className="module-card-icon"><Users size={17}/></div>
          <div className="crm-primary"><b>{member.user_id}{member.is_current_user ? " (You)" : ""}</b><small>Joined {new Date(member.created_at).toLocaleDateString()}</small></div>
          {canEditTarget ? <>
            <select aria-label={"Role for " + member.user_id} value={pendingRoles[member.id] ?? member.role} onChange={e => setPendingRoles(old => ({ ...old, [member.id]: e.target.value }))}>
              <option value="member">Member</option><option value="analyst">Analyst</option>
              {role === "owner" && <option value="admin">Admin</option>}
            </select>
            <button className="secondary" disabled={busy || (pendingRoles[member.id] ?? member.role) === member.role} onClick={() => void saveRole(member)}>Save role</button>
            <button className="crm-delete" disabled={busy} onClick={() => void removeMember(member)} aria-label={"Remove " + member.user_id}><Trash2 size={15}/></button>
          </> : <span className={"workflow-status " + member.role}>{member.role}</span>}
        </article>;
      })}
      {team?.data.length === 0 && <div className="module-empty">No workspace members found.</div>}
    </div>
    <div className="module-callout"><ShieldCheck size={17}/><div><b>Protected ownership</b><span>The owner cannot be demoted or removed. Only the owner can grant or change admin access. Removing a member revokes workspace access but does not delete their NEXUS IQ account.</span></div></div>
  </div>;
}
