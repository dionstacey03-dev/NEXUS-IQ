import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Activity, ArrowRight, Command, Eye, EyeOff, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";
import { authClient } from "./auth-client";

type Mode = "signin" | "signup" | "verify";

export default function AuthScreen() {
  const [mode, setMode] = useState<Mode>(() => sessionStorage.getItem("nexus-auth-pending-email") ? "verify" : "signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState(() => sessionStorage.getItem("nexus-auth-pending-email") || "");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (mode === "verify" && email.trim()) sessionStorage.setItem("nexus-auth-pending-email", email.trim());
    else if (mode !== "verify") sessionStorage.removeItem("nexus-auth-pending-email");
  }, [mode, email]);

  async function sendVerificationCode() {
    const result = await authClient.emailOtp.sendVerificationOtp({
      email: email.trim(),
      type: "email-verification",
    });
    if (result.error) throw new Error(result.error.message || "Unable to send a verification code.");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (mode === "signup") {
        const result = await authClient.signUp.email({ name: name.trim(), email: email.trim(), password });
        if (result.error) throw new Error(result.error.message || "Unable to create your account.");
        setMode("verify");
        setMessage("We sent a verification code to your email. Enter it below to activate your account.");
      } else if (mode === "signin") {
        const result = await authClient.signIn.email({ email: email.trim(), password });
        if (result.error) {
          const detail = result.error.message || "Unable to sign in.";
          if (/email.*verif|verif.*email/i.test(detail)) {
            await sendVerificationCode();
            setMode("verify");
            setOtp("");
            setMessage("Your email address still needs verification. We sent a fresh code; enter it below.");
          } else {
            throw new Error(detail);
          }
        }
      } else {
        const result = await authClient.emailOtp.verifyEmail({ email: email.trim(), otp: otp.trim() });
        if (result.error) throw new Error(result.error.message || "That verification code could not be accepted.");
        setMessage("Email verified. You can now sign in.");
        setMode("signin");
        setPassword("");
        setOtp("");
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function resendCode() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await sendVerificationCode();
      setMessage("A new verification code has been sent. Check your inbox and Spam folder.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to resend the verification code.");
    } finally {
      setBusy(false);
    }
  }

  function switchMode(next: Mode) {
    setMode(next);
    setError("");
    setMessage("");
    setOtp("");
  }

  return <main className="auth-shell">
    <section className="auth-brand">
      <div className="auth-brand-inner">
        <div className="brand"><span className="brand-icon"><Command size={19}/></span><span><b>NEXUS <i>IQ</i></b><small>BUSINESS INTELLIGENCE</small></span></div>
        <div className="auth-hero">
          <span className="auth-kicker"><Activity size={14}/> INTELLIGENCE THAT MOVES BUSINESS</span>
          <h1>See the signal.<br/><em>Move with clarity.</em></h1>
          <p>Bring your business data together, understand what matters, and turn insight into your next move.</p>
        </div>
        <div className="auth-brand-foot"><ShieldCheck size={16}/> Secure workspace access · Powered by Neon Auth</div>
      </div>
    </section>
    <section className="auth-form-side">
      <div className="auth-form-card">
        <div className="auth-mobile-brand"><div className="brand"><span className="brand-icon"><Command size={19}/></span><span><b>NEXUS <i>IQ</i></b><small>BUSINESS INTELLIGENCE</small></span></div></div>
        <div className="auth-heading">
          <span className="auth-overline">{mode === "signup" ? "GET STARTED" : mode === "verify" ? "ONE LAST STEP" : "WELCOME BACK"}</span>
          <h2>{mode === "signup" ? "Create your account" : mode === "verify" ? "Verify your email" : "Sign in to NEXUS IQ"}</h2>
          <p>{mode === "signup" ? "Set up your secure account to create a workspace." : mode === "verify" ? "Enter the one-time code we sent to your inbox." : "Your business intelligence workspace is waiting."}</p>
        </div>
        <form onSubmit={submit} className="auth-form">
          {mode === "signup" && <label>Full name<div className="auth-input"><UserRound size={17}/><input required autoComplete="name" value={name} onChange={e=>setName(e.target.value)} placeholder="Your name"/></div></label>}
          <label>Email address<div className="auth-input"><Mail size={17}/><input required type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@company.com" readOnly={false}/></div></label>
          {mode !== "verify" && <label>Password<div className="auth-input"><LockKeyhole size={17}/><input required minLength={8} type={showPassword?"text":"password"} autoComplete={mode==="signup"?"new-password":"current-password"} value={password} onChange={e=>setPassword(e.target.value)} placeholder="At least 8 characters"/><button type="button" className="auth-eye" onClick={()=>setShowPassword(v=>!v)} aria-label={showPassword?"Hide password":"Show password"}>{showPassword?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label>}
          {mode === "verify" && <label>Verification code<div className="auth-input"><ShieldCheck size={17}/><input required inputMode="numeric" autoComplete="one-time-code" value={otp} onChange={e=>setOtp(e.target.value)} placeholder="Enter the code from your email"/></div></label>}\n          {mode === "signin" && <button className="auth-resend" type="button" onClick={() => switchMode("verify")}>I already have a verification code</button>}
          {error && <div className="auth-alert error" role="alert">{error}</div>}
          {message && <div className="auth-alert success" role="status">{message}</div>}
          <button className="auth-submit" type="submit" disabled={busy}>{busy?"Please wait…":mode==="signup"?"Create account":mode==="verify"?"Verify email":"Sign in"} <ArrowRight size={17}/></button>
          {mode === "verify" && <button className="auth-resend" type="button" onClick={() => void resendCode()} disabled={busy}>Resend verification code</button>}
        </form>
        <div className="auth-switch">{mode==="verify"?"Already verified?":mode==="signup"?"Already have an account?":"New to NEXUS IQ?"} <button onClick={()=>switchMode(mode==="signup"||mode==="verify"?"signin":"signup")}>{mode==="signup"||mode==="verify"?"Back to sign in":"Create an account"}</button></div>
        <div className="auth-legal">By continuing, you agree to use NEXUS IQ responsibly and keep your sign-in credentials secure.</div>
      </div>
    </section>
  </main>;
}
