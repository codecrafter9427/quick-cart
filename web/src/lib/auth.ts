const TOKEN_KEY = "quickcart_admin_token";
const USER_KEY = "quickcart_admin_user";

export type DemoUser = {
  email: string;
  role: string;
  displayName: string;
};

export function saveSession(token: string, user: DemoUser): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser(): DemoUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as DemoUser;
  } catch {
    return null;
  }
}

export function isLoggedIn(): boolean {
  return Boolean(getToken());
}

/** Redirect to login when no token; returns whether the session is valid. */
export function requireAuth(router?: { replace: (path: string) => void }): boolean {
  if (typeof window === "undefined") return false;
  if (!isLoggedIn()) {
    if (router) router.replace("/login");
    else window.location.href = "/login";
    return false;
  }
  return true;
}

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8006/api/v1";