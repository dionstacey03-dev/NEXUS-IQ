import { useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, Building2, Command, Sparkles } from "lucide-react";
import { getAuthToken } from "./auth-client";

type Organization = { id: string; name: string; slug: string; role: string };

export default function WorkspaceSetup({ onCreated }: { onCreated: (organization: Organization) => void }) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const token = await getAuthToken();
      if (!token) throw new Error("Your session expired. Please sign in again.");
      const response = await fetch((import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") + "/api/v1/organizations", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify({ name: name.trim() }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Unable to create your workspace.");
      onCreated(payload as Organization);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="workspace-setup">
    <div className="workspace-setup-card">
      <div className="setup-logo"><Command size={22}/></div>
      <span className="auth-overline">YOUR BUSINESS STARTS HERE</span>
      <h1>Create your workspace</h1>
      <p>Give your team a shared home for business intelligence, leads and growth insights.</p>
      <form onSubmit={submit}>
        <label htmlFor="workspace-name">Workspace name</label>
        <div className="auth-input"><Building2 size={17}/><input id="workspace-name" required minLength={2} maxLength={160} value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Northstar Studio"/></div>
        {error && <div className="auth-alert error" role="alert">{error}</div>}
        <button className="auth-submit" disabled={busy}>{busy?"Creating workspace…":"Create workspace"} <ArrowRight size={17}/></button>
      </form>
      <small><Sparkles size={13}/> You will be the workspace owner.</small>
    </div>
  </main>;
}
