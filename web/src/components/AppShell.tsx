"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearSession, getUser } from "@/lib/auth";

type NavItem = { href: string; label: string; enabled: boolean };

const PRIMARY_NAV: NavItem[] = [
  { href: "/", label: "Overview", enabled: true },
  { href: "/products", label: "Products", enabled: true },
  { href: "/inventory", label: "Inventory", enabled: true },
  { href: "/stores", label: "Stores", enabled: true },
  { href: "/orders", label: "Orders", enabled: true },
  { href: "/pick", label: "Picking", enabled: true },
  { href: "/deliveries", label: "Deliveries", enabled: true },
  { href: "/partners", label: "Partners", enabled: true },
  { href: "/ai", label: "AI", enabled: true },
  { href: "/support", label: "Support", enabled: true },
];

const COMING_SOON: NavItem[] = [
  { href: "#customers", label: "Customers", enabled: false },
  { href: "#promotions", label: "Promotions", enabled: false },
  { href: "#reports", label: "Reports", enabled: false },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const user = getUser();

  function logout() {
    clearSession();
    router.push("/login");
  }

  function isActive(href: string): boolean {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[var(--bg)]">
      <aside className="md:w-64 md:sticky md:top-0 md:h-screen border-b md:border-b-0 md:border-r border-[var(--border)] bg-[var(--bg-elevated)] p-4 flex flex-col gap-5 shadow-[var(--shadow-sm)]">
        <div className="flex items-center gap-3 px-1">
          <span className="brand-mark" aria-hidden>
            Q
          </span>
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--muted)]">
              Dark store ops
            </p>
            <h1 className="text-lg font-semibold tracking-tight text-[var(--accent)]">
              QuickCart
            </h1>
          </div>
        </div>

        <nav className="flex flex-col gap-4 text-sm overflow-y-auto flex-1">
          <div>
            <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-[var(--muted)]">
              Console
            </p>
            <div className="flex flex-col gap-0.5">
              {PRIMARY_NAV.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={isActive(item.href) ? "nav-link-active" : "nav-link"}
                >
                  {item.label}
                </Link>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-[var(--muted)]">
              Coming soon
            </p>
            <div className="flex flex-col gap-0.5">
              {COMING_SOON.map((item) => (
                <span
                  key={item.label}
                  className="disabled-link flex items-center justify-between rounded-[var(--radius-sm)] px-3 py-2 text-[var(--muted)]"
                  title="Coming soon"
                >
                  {item.label}
                  <span className="text-[10px] uppercase tracking-wide text-[var(--lime)]">
                    Soon
                  </span>
                </span>
              ))}
            </div>
          </div>
        </nav>

        <div className="mt-auto pt-4 border-t border-[var(--border)] text-xs text-[var(--muted)]">
          <p className="font-medium text-[var(--ink)]">{user?.displayName ?? "Demo admin"}</p>
          <p className="mt-0.5 capitalize">{user?.role?.replace(/_/g, " ") ?? "guest"}</p>
          <button type="button" onClick={logout} className="btn-ghost mt-2 px-0 py-1 text-xs">
            Sign out
          </button>
        </div>
      </aside>
      <main className="flex-1 p-5 md:p-8 overflow-x-hidden">{children}</main>
    </div>
  );
}