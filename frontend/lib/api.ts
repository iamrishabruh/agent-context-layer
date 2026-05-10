"use client";

import type {
  AgentRequest,
  AgentTrace,
  Approval,
  ContextPacket,
  DashboardSummary,
  Persona,
  Policy,
  Source,
  Token,
  AuditEvent,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "acl.token";
const PERSONA_KEY = "acl.persona";

export function getToken(): Token | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(TOKEN_KEY);
  return raw ? (JSON.parse(raw) as Token) : null;
}

export function setToken(token: Token | null) {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_KEY, JSON.stringify(token));
  else window.localStorage.removeItem(TOKEN_KEY);
}

export function getPersonaCache(): Persona[] | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(PERSONA_KEY);
  return raw ? (JSON.parse(raw) as Persona[]) : null;
}

export function setPersonaCache(personas: Persona[]) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(PERSONA_KEY, JSON.stringify(personas));
}

async function http<T>(
  path: string,
  init: RequestInit & { auth?: boolean } = {}
): Promise<T> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
    ...((init.headers as Record<string, string>) ?? {}),
  };
  if (init.auth !== false) {
    const tok = getToken();
    if (tok) headers["authorization"] = `Bearer ${tok.access_token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail: string;
    try {
      const data = await res.json();
      detail = typeof data?.detail === "string" ? data.detail : JSON.stringify(data);
    } catch {
      detail = `${res.status} ${res.statusText}`;
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as unknown as T;
  return (await res.json()) as T;
}

export const api = {
  // Auth
  listPersonas: () =>
    http<Persona[]>("/auth/personas", { auth: false, method: "GET" }),
  loginPersona: (email: string) =>
    http<Token>("/auth/persona", {
      auth: false,
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  me: () => http<Persona & { id: string; org_id: string }>("/auth/me"),

  // Sources
  listSources: () => http<Source[]>("/sources"),
  syncSources: () => http<{ synced: Record<string, number> }>("/sources/sync", { method: "POST" }),
  sourcePermissions: () =>
    http<{ role: string; permitted: any[]; denied: any[] }>("/sources/permissions"),

  // Context
  searchContext: (query: string, top_k = 8) =>
    http<ContextPacket>("/context/search", {
      method: "POST",
      body: JSON.stringify({ query, top_k }),
    }),

  // Agent
  submitRequest: (query: string) =>
    http<AgentTrace>("/agent/requests", {
      method: "POST",
      body: JSON.stringify({ query }),
    }),
  listRequests: (limit = 20) =>
    http<AgentRequest[]>(`/agent/requests?limit=${limit}`),
  getRequest: (id: string) => http<AgentTrace>(`/agent/requests/${id}`),

  // Approvals
  listApprovals: () => http<Approval[]>("/approvals"),
  decideApproval: (id: string, approve: boolean, note?: string) =>
    http<{ approved: boolean; executed: boolean; summary: string }>(
      `/approvals/${id}`,
      {
        method: "POST",
        body: JSON.stringify({ approve, note }),
      }
    ),

  // Audit
  listAudit: (limit = 100) => http<AuditEvent[]>(`/audit?limit=${limit}`),

  // Policies
  listPolicies: () => http<Policy[]>("/policies"),

  // Dashboard
  dashboard: () => http<DashboardSummary>("/dashboard/summary"),
};
