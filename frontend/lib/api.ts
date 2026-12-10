const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export function getApiOrigin(): string {
  return API_BASE.replace(/\/api\/v1\/?$/, "");
}

export function getTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: localStorage.getItem("ca_access_token"),
    refresh: localStorage.getItem("ca_refresh_token"),
  };
}

export function setTokens(access: string, refresh?: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem("ca_access_token", access);
  if (refresh) localStorage.setItem("ca_refresh_token", refresh);
}

export function clearTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("ca_access_token");
  localStorage.removeItem("ca_refresh_token");
}

export function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (typeof err === "object" && err !== null && (err as { name?: string }).name === "AbortError")
  );
}

async function refreshAccessToken(signal?: AbortSignal | null): Promise<string | null> {
  const { refresh } = getTokens();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
      signal: signal ?? undefined,
    });
    if (!res.ok) return null;
    const data = await res.json();
    if (data.access_token) {
      setTokens(data.access_token, data.refresh_token);
      return data.access_token;
    }
    return null;
  } catch {
    return null;
  }
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<T> {
  const { access } = getTokens();
  const headers = new Headers(options.headers || {});
  if (access && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${access}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && retryOnAuth) {
    const newAccess = await refreshAccessToken(options.signal);
    if (newAccess) {
      headers.set("Authorization", `Bearer ${newAccess}`);
      const retryRes = await fetch(`${API_BASE}${path}`, { ...options, headers });
      if (!retryRes.ok) {
        const errBody = await retryRes.json().catch(() => ({}));
        throw new Error(errBody.detail || `Request failed (${retryRes.status})`);
      }
      return retryRes.json() as Promise<T>;
    }
    clearTokens();
    throw new Error("Session expired. Please sign in again.");
  }

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return res.json() as Promise<T>;
  }
  return (await res.text()) as unknown as T;
}
