import { useEffect, useState } from "react";
import { getAuthToken, authClient } from "./auth-client";
import { CheckCircle2, AlertCircle, LoaderCircle, LogOut } from "lucide-react";

export function InvitationAcceptance({ token, onComplete }: { token: string; onComplete: () => void }) {
  const [state, setState] = useState<"loading" | "accepted" | "error">("loading");
  const [message, setMessage] = useState("Checking your invitation…");

  useEffect(() => {
    let cancelled = false;
    async function accept() {
      try {
        const jwt = await getAuthToken();
        if (!jwt) throw new Error("Your session expired. Please sign in again.");
        const response = await fetch(
          (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") +
            "/api/v1/organizations/invitations/" + encodeURIComponent(token) + "/accept",
          { method: "POST", headers: { Authorization: "Bearer " + jwt } },
        );
        const data = await response.json().catch(() => ({ detail: "Unexpected server response" }));
        if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Unable to accept invitation.");
        if (!cancelled) {
          setMessage("You now have " + data.role + " access to this workspace.");
          setState("accepted");
        }
      } catch (error) {
        if (!cancelled) {
          setMessage(error instanceof Error ? error.message : "Unable to accept this invitation.");
          setState("error");
        }
      }
    }
    void accept();
    return () => { cancelled = true; };
  }, [token]);

  return <main className="auth-screen">
    <section className="panel auth-panel">
      <div className="eyebrow"><span/> NEXUS IQ · WORKSPACE INVITATION</div>
      {state === "loading" && <LoaderCircle size={28} className="auth-spinner"/>}
      {state === "accepted" && <CheckCircle2 size={30}/>}
      {state === "error" && <AlertCircle size={30}/>}
      <h1>{state === "accepted" ? "Invitation accepted" : state === "error" ? "Invitation not accepted" : "Verifying invitation"}</h1>
      <p className="module-description">{message}</p>
      {state === "accepted" && <button className="primary" onClick={onComplete}>Continue to workspace</button>}
      {state === "error" && <button className="secondary" onClick={() => void authClient.signOut()}><LogOut size={15}/>Sign out and switch account</button>}
    </section>
  </main>;
}
