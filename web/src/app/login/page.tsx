"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { API_BASE, isLoggedIn, saveSession } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@demo.quickcart.local");
  const [password, setPassword] = useState("demo-password");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isLoggedIn()) router.replace("/");
  }, [router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/auth/demo-login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (res.status === 401) {
        const data = await res.json().catch(() => null);
        setError(data?.error?.message ?? "Invalid email or password");
        return;
      }
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setError(
          data?.error?.message ??
            `Login failed (${res.status}). Is the API running on :8006?`,
        );
        return;
      }
      const data = await res.json();
      saveSession(data.access_token, {
        email: data.email ?? email,
        role: data.role,
        displayName: data.display_name ?? data.email ?? email,
      });
      router.push("/");
    } catch {
      setError(
        "Cannot reach API. Start the QuickCart backend (uvicorn on :8006) and try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-shell">
      <aside className="login-brand">
        <div className="login-brand-inner">
          <span className="brand-mark login-brand-mark">Q</span>
          <h1 className="login-wordmark">QuickCart</h1>
          <p className="login-tagline">
            Instant ops for instant commerce.
          </p>
          <p className="login-tagline-sub">
            Dark-store console — catalog, fulfillment, deliveries, and AI insights in one place.
          </p>
          <div className="login-brand-accent" aria-hidden />
        </div>
      </aside>

      <div className="login-form-wrap">
        <div className="w-full max-w-md">
          <p className="page-eyebrow">Admin sign-in</p>
          <h2 className="page-title mt-1 text-2xl">Welcome back</h2>
          <p className="page-desc mb-6">
            Demo credentials from the project README. Tokens stay in session storage for API calls.
          </p>
          <form onSubmit={onSubmit} className="panel login-panel space-y-4 p-6">
            <label className="label">
              <span>Email</span>
              <input
                className="input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="username"
              />
            </label>
            <label className="label">
              <span>Password</span>
              <input
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
            </label>
            {error ? (
              <p
                role="alert"
                className="rounded-[var(--radius-sm)] border border-[var(--danger)]/20 bg-[var(--danger-soft)] px-3 py-2 text-sm text-[var(--danger)]"
              >
                {error}
              </p>
            ) : null}
            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
              {loading ? "Signing in…" : "Sign in (demo)"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}