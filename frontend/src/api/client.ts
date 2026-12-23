const DEFAULT_RENDER_API = "https://upi-fraudwatch-api.onrender.com";
const RAW_ENV_API = (import.meta.env.VITE_API_URL || "").trim().replace(/\/+$/, "");
const IS_VERCEL_HOST =
  typeof window !== "undefined" && window.location.hostname.endsWith(".vercel.app");
const RESOLVED_API_ORIGIN = RAW_ENV_API || (IS_VERCEL_HOST ? DEFAULT_RENDER_API : "");
const API_BASE = RESOLVED_API_ORIGIN ? `${RESOLVED_API_ORIGIN}/api/v1` : "/api/v1";

export function getStoredToken(): string | null {
  return localStorage.getItem("fw_access_token");
}

export function setStoredTokens(access: string, refresh: string): void {
  localStorage.setItem("fw_access_token", access);
  localStorage.setItem("fw_refresh_token", refresh);
}

export function clearStoredTokens(): void {
  localStorage.removeItem("fw_access_token");
  localStorage.removeItem("fw_refresh_token");
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(init.headers as Record<string, string> | undefined),
  };
  if (!(init.body instanceof FormData)) {
    headers["Content-Type"] = headers["Content-Type"] || "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let res = await fetch(`${API_BASE}${path}`, { ...init, headers });

  if (res.status === 401 && localStorage.getItem("fw_refresh_token")) {
    const refreshRes = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: localStorage.getItem("fw_refresh_token") }),
    });
    if (refreshRes.ok) {
      const tokData = await refreshRes.json();
      setStoredTokens(tokData.access_token, tokData.refresh_token);
      headers["Authorization"] = `Bearer ${tokData.access_token}`;
      res = await fetch(`${API_BASE}${path}`, { ...init, headers });
    } else {
      clearStoredTokens();
    }
  }

  if (!res.ok) {
    if (res.status === 405 && !RESOLVED_API_ORIGIN && window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1") {
      throw new Error(
        "Backend API URL is not configured (HTTP 405 from static host). Set VITE_API_URL to your Render backend URL in Vercel Settings -> Environment Variables and Redeploy."
      );
    }
    const errText = await res.text();
    let msg = `Request failed (${res.status})`;
    try {
      const parsed = JSON.parse(errText);
      msg = parsed.detail || msg;
    } catch {
      if (errText) msg = errText;
    }
    throw new Error(msg);
  }

  return res.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; refresh_token: string; user: any }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => apiFetch<any>("/auth/me"),
  listUsers: () => apiFetch<any[]>("/auth/users"),
  createUser: (payload: { email: string; password: string; role: string }) =>
    apiFetch<any>("/auth/users", { method: "POST", body: JSON.stringify(payload) }),

  getSummary: () => apiFetch<any>("/metrics/summary"),
  getTimeseries: (limit = 60) => apiFetch<any[]>(`/metrics/timeseries?limit=${limit}`),
  getHourlyFraudRate: () => apiFetch<any[]>("/metrics/hourly-fraud-rate"),
  getAmountDistribution: () => apiFetch<any[]>("/metrics/amount-distribution"),
  getSpeedFraudRate: () => apiFetch<any[]>("/metrics/speed-fraud-rate"),
  getPerformance: (threshold = 0.3) => apiFetch<any>(`/metrics/performance?threshold=${threshold}`),

  listTransactions: (params: URLSearchParams) =>
    apiFetch<any>(`/transactions?${params.toString()}`),
  getTransactionDetail: (id: number) => apiFetch<any>(`/transactions/${id}`),
  uploadCsv: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<any>("/transactions/upload-csv", { method: "POST", body: fd });
  },

  listAlerts: (status?: string) =>
    apiFetch<any>(`/alerts${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  reviewAlert: (id: number, status: "confirmed_fraud" | "false_alarm", notes?: string) =>
    apiFetch<any>(`/alerts/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),

  getModelParams: () => apiFetch<any>("/model/params"),
  updateThresholds: (payload: {
    suspicious_threshold: number;
    fraudulent_threshold: number;
    binary_threshold: number;
  }) => apiFetch<any>("/model/thresholds", { method: "PUT", body: JSON.stringify(payload) }),
  suggestThresholds: () => apiFetch<any>("/model/suggest-thresholds", { method: "POST" }),
  rebuildModel: () => apiFetch<any>("/model/rebuild", { method: "POST" }),
  listVersions: () => apiFetch<any[]>("/model/versions"),
  rollbackVersion: (id: number) => apiFetch<any>(`/model/rollback/${id}`, { method: "POST" }),
  explainTransaction: (payload: {
    hour: number;
    amount_inr: number;
    speed_kmph?: number;
    distance_km?: number;
    time_since_last_min?: number;
    region_changed?: boolean;
  }) => apiFetch<any>("/model/explain", { method: "POST", body: JSON.stringify(payload) }),

  listApiKeys: () => apiFetch<any[]>("/model/api-keys"),
  createApiKey: (name: string) =>
    apiFetch<any>("/model/api-keys", { method: "POST", body: JSON.stringify({ name }) }),
  revokeApiKey: (id: number) => apiFetch<any>(`/model/api-keys/${id}`, { method: "DELETE" }),
  listAuditLogs: () => apiFetch<any[]>("/model/audit-logs"),

  getSimulatorStatus: () => apiFetch<any>("/simulator/status"),
  startSimulator: () => apiFetch<any>("/simulator/start", { method: "POST" }),
  stopSimulator: () => apiFetch<any>("/simulator/stop", { method: "POST" }),
  configureSimulator: (rate_per_sec: number, fraud_injection_rate: number) =>
    apiFetch<any>("/simulator/config", {
      method: "PUT",
      body: JSON.stringify({ rate_per_sec, fraud_injection_rate }),
    }),
};
