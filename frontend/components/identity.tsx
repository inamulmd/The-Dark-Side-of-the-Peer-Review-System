"use client";
import Link from "next/link";
import { useState, useEffect, type FormEvent } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Mail,
  LockKeyhole,
  UserRound,
  ArrowLeft,
  CheckCircle2,
  LoaderCircle,
} from "lucide-react";
import { api, message } from "@/lib/api";
import { Brand, Contours } from "./brand";

const copy: Record<string, [string, string, string]> = {
  login: ["Welcome back", "Sign in to your research workspace.", "Sign in"],
  register: [
    "Create your account",
    "Start with an author profile. You can add your affiliation later.",
    "Create account",
  ],
  forgot: [
    "Reset your password",
    "Enter your account email to request a reset link.",
    "Send reset link",
  ],
  verify: [
    "Confirm your email",
    "Verify this address to activate your author account.",
    "Verify email",
  ],
  reset: [
    "Choose a password",
    "Use at least 12 characters for your new password.",
    "Update password",
  ],
};

export default function Identity({ screen }: { screen: string }) {
  const [title, description, cta] = copy[screen];
  const login = screen === "login",
    register = screen === "register";
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [healthy, setHealthy] = useState<boolean | null>(null);
  useEffect(() => {
    api("/health")
      .then(() => setHealthy(true))
      .catch(() => setHealthy(false));
    if (login)
      api("/auth/me")
        .then(() => location.replace("/dashboard"))
        .catch(() => {});
  }, [login]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(
      new FormData(event.currentTarget).entries(),
    );
    if (screen === "verify" || screen === "reset")
      body.token = location.hash.slice(1);
    if ("token" in body && !body.token) {
      setError("Open the complete link from your email.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api("/auth/" + screen, "POST", body);
      if (login) {
        location.replace("/dashboard");
        return;
      }
      if ("token" in body) history.replaceState(null, "", location.pathname);
      setDone(
        register || screen === "forgot"
          ? "Check your inbox"
          : screen === "verify"
            ? "Email verified"
            : "Password updated",
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  const inbox = register || screen === "forgot";
  return (
    <main className="auth-page">
      <aside className="cover">
        <Brand />
        <div className="cover-copy">
          <h1>
            Peer review,
            <br />
            <em>in focus.</em>
          </h1>
          <p>
            One workspace for authors, reviewers,
            <br className="wide" /> and editors to advance research.
          </p>
        </div>
        <Contours />
        <div className="plate">
          PeerLens AI <span /> Academic publishing
        </div>
      </aside>
      <section className="form-side">
        <div className="auth-box">
          {done ? (
            <div role="status">
              <CheckCircle2 size={40} className="success-icon" />
              <h2>{done}</h2>
              <p>
                {inbox
                  ? "If your address is eligible, you’ll find a single-use link in the local development inbox. It expires in 30 minutes."
                  : "You can now sign in with your email and password."}
              </p>
              {inbox && (
                <a
                  className="primary"
                  target="_blank"
                  rel="noreferrer"
                  href={`http://127.0.0.1:${location.port === "3100" ? "18026" : "18025"}`}
                >
                  Open local inbox <ArrowRight size={18} />
                </a>
              )}
              <Link className={inbox ? "back" : "primary"} href="/login">
                Return to sign in
              </Link>
            </div>
          ) : (
            <>
              <h2>{title}</h2>
              <p>{description}</p>
              <form
                method="post"
                onSubmit={submit}
                className="auth-form"
                inert={healthy === null}
              >
                {register && (
                  <label>
                    Full name
                    <span className="input-wrap">
                      <UserRound />
                      <input
                        name="display_name"
                        placeholder="Your full name"
                        autoComplete="name"
                        required
                        maxLength={100}
                      />
                    </span>
                  </label>
                )}
                {(register || login || screen === "forgot") && (
                  <label>
                    Email address
                    <span className="input-wrap">
                      <Mail />
                      <input
                        name="email"
                        type="email"
                        placeholder="you@university.edu"
                        autoComplete="email"
                        required
                      />
                    </span>
                  </label>
                )}
                {(register || login || screen === "reset") && (
                  <div>
                    <div className="field-top">
                      <label htmlFor="password">
                        {screen === "reset" ? "New password" : "Password"}
                      </label>
                      {login && <Link href="/forgot">Forgot password?</Link>}
                    </div>
                    <span className="input-wrap">
                      <LockKeyhole />
                      <input
                        id="password"
                        name={screen === "reset" ? "new_password" : "password"}
                        type={show ? "text" : "password"}
                        required
                        minLength={login ? 1 : 12}
                        maxLength={256}
                        autoComplete={
                          login ? "current-password" : "new-password"
                        }
                        placeholder={
                          login
                            ? "Enter your password"
                            : "At least 12 characters"
                        }
                      />
                      <button
                        type="button"
                        aria-label={show ? "Hide password" : "Show password"}
                        onClick={() => setShow(!show)}
                      >
                        {show ? <EyeOff /> : <Eye />}
                      </button>
                    </span>
                  </div>
                )}
                {error && (
                  <p className="error" role="alert">
                    {error}
                  </p>
                )}
                <button className="primary" disabled={busy || healthy === null}>
                  {busy ? (
                    <LoaderCircle className="spin" />
                  ) : (
                    <>
                      {cta}
                      <ArrowRight size={18} />
                    </>
                  )}
                </button>
              </form>
              {login ? (
                <div className="auth-switch">
                  New to PeerLens?{" "}
                  <Link href="/register">Create an account</Link>
                </div>
              ) : (
                <Link className="back" href="/login">
                  <ArrowLeft size={16} /> Back to sign in
                </Link>
              )}
            </>
          )}
        </div>
        <div className="local-status">
          <span data-ready={healthy} />{" "}
          {healthy === null
            ? "Checking connection"
            : healthy
              ? "Local workspace"
              : "API unavailable"}
        </div>
      </section>
    </main>
  );
}
