export type Persona = {
  email: string;
  name: string;
  role: "intern" | "engineer" | "manager" | "exec" | "admin";
};

export type Token = {
  access_token: string;
  token_type: string;
  user_id: string;
  role: Persona["role"];
  name: string;
  email: string;
};

export type Source = {
  id: string;
  kind: string;
  name: string;
  tags: string[];
  required_role: string;
  last_synced_at: string | null;
};

export type ContextHit = {
  id: string;
  kind: "document" | "message";
  source_kind: string;
  source_name: string;
  title: string;
  snippet: string;
  score: number;
  project: string | null;
  owner_email: string | null;
  updated_at: string;
  stale: boolean;
  redacted: boolean;
};

export type ContextPacket = {
  request_id: string | null;
  user: Record<string, unknown>;
  query: string;
  retrieved: ContextHit[];
  graph: { type: string; label: string; edge: string }[];
  permitted_sources: string[];
  denied_sources: string[];
  signals: Record<string, unknown>;
  confidence: number;
};

export type AgentRequest = {
  id: string;
  query: string;
  status: string;
  trace_id: string;
  created_at: string;
};

export type AgentPlan = {
  id: string;
  provider: string;
  model: string;
  rationale: string;
  summary: string;
  confidence: number;
  raw_output: Record<string, unknown>;
};

export type AgentAction = {
  id: string;
  tool: string;
  args: Record<string, unknown>;
  risk: "low" | "medium" | "high";
  status: string;
  result: Record<string, unknown> | null;
  reason: string | null;
  created_at: string;
};

export type AuditEvent = {
  id: string;
  request_id: string | null;
  user_id: string | null;
  trace_id: string;
  kind: string;
  actor: string;
  summary: string;
  payload: Record<string, unknown>;
  created_at: string;
};

export type AgentTrace = {
  request: AgentRequest;
  packet: ContextPacket;
  plan: AgentPlan | null;
  actions: AgentAction[];
  audit: AuditEvent[];
  final_status: string;
  final_message: string;
};

export type Approval = {
  id: string;
  action_id: string;
  rule_id: string;
  approver_role: string;
  reason: string | null;
  status: string;
  created_at: string;
  decided_at: string | null;
  decision_note: string | null;
  tool: string;
  tool_args: Record<string, unknown>;
  risk: "low" | "medium" | "high";
};

export type Policy = {
  rule_id: string;
  description: string | null;
  when: Record<string, unknown>;
  then: Record<string, unknown>;
  enabled: boolean;
};

export type DashboardSummary = {
  sources_count: number;
  requests_count: number;
  pending_approvals: number;
  recent_requests: { id: string; query: string; status: string; created_at: string }[];
  recent_audit: {
    id: string;
    kind: string;
    actor: string;
    summary: string;
    created_at: string;
  }[];
};
