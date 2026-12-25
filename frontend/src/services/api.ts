/** HTTP client for the local JARVIS backend. The token is injected by Electron at runtime. */

function defaultBaseUrl(): string {
  const env = import.meta.env.VITE_JARVIS_API as string | undefined;
  if (env) return env;
  // In a browser (dev server / preview), use the same origin and let Vite proxy
  // /api and /ws to the local backend. The Electron renderer always uses the
  // bridge-injected loopback URL and token.
  if (typeof window !== 'undefined' && /^https?:$/.test(window.location.protocol)) {
    return window.location.origin;
  }
  return 'http://127.0.0.1:8765';
}

let baseUrl = defaultBaseUrl();
let token = (import.meta.env.VITE_JARVIS_TOKEN as string | undefined) || 'dev-token';
export let isElectron = false;

export async function initBackend(): Promise<{ baseUrl: string; token: string; isElectron: boolean }> {
  if (typeof window !== 'undefined' && window.jarvis) {
    const info = await window.jarvis.getBackend();
    isElectron = true;
    if (!info || !info.baseUrl || !info.token) {
      throw new Error('The local backend is not ready yet.');
    }
    baseUrl = info.baseUrl.replace(/\/$/, '');
    token = info.token;
  }
  return { baseUrl, token, isElectron };
}

export function getBackendInfo() {
  return { baseUrl, token, isElectron };
}

export function apiBase() {
  return baseUrl;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

type Opts = { method?: string; body?: unknown; raw?: BodyInit; headers?: Record<string, string>; signal?: AbortSignal };

export async function api<T = unknown>(path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = { 'X-Jarvis-Token': token, ...(opts.headers || {}) };
  let body: BodyInit | undefined;
  if (opts.raw !== undefined) {
    body = opts.raw;
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }
  let res: Response;
  try {
    res = await fetch(`${baseUrl}${path}`, { method: opts.method || (body !== undefined ? 'POST' : 'GET'), headers, body, signal: opts.signal });
  } catch (err) {
    throw new ApiError(err instanceof Error ? err.message : 'Cannot reach the JARVIS backend', 0);
  }
  let data: unknown = null;
  const text = await res.text();
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail = (data as { detail?: string } | null)?.detail;
    throw new ApiError(typeof detail === 'string' ? detail : `Request failed (${res.status})`, res.status);
  }
  return data as T;
}

export function wsUrl(): string {
  const u = new URL(baseUrl);
  const proto = u.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${u.host}/ws?token=${encodeURIComponent(token)}`;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const r = await fetch(`${baseUrl}/api/health`);
    return r.ok;
  } catch {
    return false;
  }
}
