"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { requireAuth } from "@/lib/auth";
import { AppShell } from "@/components/AppShell";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!requireAuth(router)) return;
    setReady(true);
  }, [router]);

  if (!ready) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3 bg-[var(--bg)] text-[var(--muted)]">
        <div className="skeleton h-8 w-8 rounded-full" />
        <p className="text-sm">Loading session…</p>
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}