import { useCallback, useEffect, useState } from "react";
import { getAuthToken } from "./auth-client";
import { UserPlus, Users, ShieldCheck, Trash2, Copy, Mail } from "lucide-react";

type Member = { id: string; user_id: string; role: "owner" | "admin" | "analyst" | "member"; created_at: string; is_current_user?: boolean };
type Invitation = { id: string; email: string; role: "admin" | "analyst" | "member"; status: string; created_at: string; expires_at: string };
type TeamData = { data: Member[]; member_count: number; member_limit: number | null; plan_id: string };

export function TeamManagementPanel({ organizationId, role }: { organizationId: string; role: string }) {
  const [team, setTeam] = useState<TeamData | null>(null);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<"member" | "analyst" | "admin">("member");
  const [createdInviteUrl, setCreatedInviteUrl] = useState("");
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
    try {
      const [members, inviteData] = await Promise.all([
        request("/members") as Promise<TeamData>,
        canManage ? request("/invitations") as Promise<{ data: Invitation[] }> : Promise.resolve({ data: [] }),
      ]);
      setTeam(members);
      setInvitations(inviteData.data);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load workspace team"); }
  }, [request, canManage]);

  useEffect(() => { void refresh(); }, [refresh]);

  async function inviteMember(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManage || busy || !inviteEmail.trim()) return;
    setBusy(true); setError(""); setNotice(""); setCreatedInviteUrl("");
    try {
      const result = await request("/invitations", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail.trim(), role: inviteRole }),
      }) as { invitation_url: string; email: string; delivery: "sent" | "share_link"; message: string };
      setCreatedInviteUrl(result.invitation_url);
      setInviteEmail("");
      setInviteRole("member");
      setNotice(result.delivery === "sent" ? "Invitation email sent. You can also copy the link as a backup." : result.message);
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create invitation"); }
    finally { setBusy(false); }
  }

  async function copyInviteLink() {
    if (!createdInviteUrl) return;
    try {
      await navigator.clipboard.writeText(createdInviteUrl);
      setNotice("Invitation link copied.");
    } catch {
      setError("Clipboard access was blocked. Copy the invitation link from the field.");
    }
  }

  async function revokeInvitation(invitation: Invitation) {
    if (busy || !window.confirm("Revoke the invitation for " + invitation.email + "?")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await request("/invitations/" + invitation.id, { method: "DELETE" });
      setNotice("Invitation revoked.");
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to revoke invitation"); }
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

  const reservedSeats = (team?.member_count || 0) + invitations.length;
  const atLimit = team?.member_limit !== null && team !== null && reservedSeats >= team.member_limit;
  return <div className="module-page">
    <div className="eyebrow"><span/> WORKSPACE ADMINISTRATION</div>
    <h1>Team & permissions</h1>
    <p className="module-description">Invite people by email. Workspace access is activated only after they sign in with that same verified Neon Auth email.</p>
    <div className="module-callout"><ShieldCheck size={18}/><div><b>Verified account invitations</b><span>Owners and admins can invite members. The invitation is tied to the invited email, expires after seven days and can only be accepted by its verified account. Only owners can grant admin access.</span></div></div>
    {error && <div className="crm-error" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    {team && <div className="metrics analytics-metrics">
      <article className="metric"><div className="metric-top"><span>Workspace members</span></div><strong>{team.member_count}{team.member_limit === null ? " / Unlimited" : " / " + team.member_limit}</strong><div className="metric-foot"><b>{team.plan_id.toUpperCase()} plan</b><span>Includes the owner</span></div></article>
      <article className="metric"><div className="metric-top"><span>Available seats</span></div><strong>{team.member_limit === null ? "Unlimited" : Math.max(0, team.member_limit - reservedSeats)}</strong><div className="metric-foot"><b>{invitations.length} pending invitation(s)</b><span>Invitations reserve a seat</span></div></article>
    </div>}
    {canManage && <form className="panel crm-form" onSubmit={inviteMember}>
      <h3><Mail size={17}/> Invite a teammate</h3>
      <p className="module-description">Send a secure, one-time invitation to the recipient by email. If email delivery is not configured or temporarily unavailable, you can copy and share the invitation link.</p>
      <div className="planner-fields">
        <input type="email" required value={inviteEmail} onChange={e => setInviteEmail(e.target.value)} placeholder="teammate@example.com" maxLength={254}/>
        <select aria-label="Invitation role" value={inviteRole} onChange={e => setInviteRole(e.target.value as "member" | "analyst" | "admin")}>
          <option value="member">Member — CRM and content</option>
          <option value="analyst">Analyst — read-only</option>
          {role === "owner" && <option value="admin">Admin — workspace management</option>}
        </select>
        <button className="primary" disabled={busy || !inviteEmail.trim() || atLimit}><UserPlus size={15}/>{busy ? "Sending…" : "Send invitation"}</button>
      </div>
      {createdInviteUrl && <div className="planner-fields">
        <input aria-label="Invitation link" readOnly value={createdInviteUrl}/>
        <button type="button" className="secondary" onClick={() => void copyInviteLink()}><Copy size={15}/>Copy link</button>
      </div>}
      {atLimit && <p className="crm-error">All member seats are used or reserved. Revoke an invitation or upgrade the plan to add someone.</p>}
    </form>}
    {canManage && <><div className="section-head"><div><h2>Pending invitations</h2><p>{invitations.length} invitation(s) awaiting acceptance</p></div><button className="link" onClick={() => void refresh()}>↻ Refresh</button></div>
    <div className="panel crm-list">
      {invitations.map(invitation => <article className="content-row" key={invitation.id}>
        <div className="module-card-icon"><Mail size={17}/></div>
        <div className="crm-primary"><b>{invitation.email}</b><small>{invitation.role} · Expires {new Date(invitation.expires_at).toLocaleDateString()}</small></div>
        <span className="workflow-status pending">pending</span>
        <button className="crm-delete" disabled={busy} onClick={() => void revokeInvitation(invitation)} aria-label={"Revoke invitation for " + invitation.email}><Trash2 size={15}/></button>
      </article>)}
      {invitations.length === 0 && <div className="module-empty">No pending invitations.</div>}
    </div></>}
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
