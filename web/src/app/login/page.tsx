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
      setError("Cannot reach API. Start the QuickCart backend (uvicorn on :8006) and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-[var(--bg)]">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center gap-3">
          <span className="brand-mark">Q</span>
          <div>
            <p className="page-eyebrow">Admin console</p>
            <h1 className="page-title text-[var(--accent)]">QuickCart</h1>
          </div>
        </div>
        <p className="page-desc mb-6">
          Demo login against the local API. Uses seeded admin credentials from the project README.
        </p>
        <form onSubmit={onSubmit} className="panel space-y-4 p-6">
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
            <p className="rounded-[var(--radius-sm)] bg-[var(--danger-soft)] px-3 py-2 text-sm text-[var(--danger)]">
              {error}
            </p>
          ) : null}
          <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
            {loading ? "Signing in…" : "Sign in (demo)"}
          </button>
        </form>
      </div>
    </div>
  );
}