export interface FeishuStatus {
  configured: boolean;
  thread_running: boolean;
  last_error: string | null;
}

export interface DashboardOverview {
  generated_at: string;
  service: {
    status: string;
    port: number;
    active_sessions: number;
  };
  feishu: FeishuStatus;
  metrics: {
    today_orders: number;
    today_sales: number;
    ad_spend: number;
    roas: number | null;
    reconcile_diffs: number;
    high_severity_diffs: number;
    last_sync_at: string | null;
  };
  pending_interventions: readonly Intervention[];
}

export interface Intervention {
  id: string;
  reason: string;
  thread_id: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  resolved_at: string | null;
  review_comment: string;
  context: Readonly<Record<string, string | number | boolean>>;
  actionable: boolean;
}

export interface AgentItem {
  id: string;
  name: string;
  description: string;
  kind: string;
}

export interface SyncTask {
  id?: string;
  platform: string;
  data_type: string;
  status: string;
  result: string | null;
  updated_at: string | null;
  reference_id?: string;
  rule?: string;
  severity?: "high" | "medium" | "low" | string;
  expected?: number;
  actual?: number;
  amount?: number;
  currency?: string;
  quantity?: number;
  detail?: string;
}

export interface SourceStatus {
  id: string;
  name: string;
  content: string;
  status: "data_available" | "not_connected";
  status_label: string;
  record_count: number;
  last_activity_at: string | null;
  data_types: readonly string[];
  connector: string;
}

export interface SyncPageData {
  generated_at: string;
  summary: {
    orders: number;
    payments: number;
    ad_spends: number;
    differences: number;
  };
  sources: readonly SourceStatus[];
  items: readonly SyncTask[];
}

export interface ReconcilePageData {
  generated_at: string;
  summary: { total: number; high: number; medium: number; low: number };
  sources: readonly SourceStatus[];
  items: readonly SyncTask[];
}

export interface AftersalePageData {
  generated_at: string;
  summary: { total: number; pending: number; approved: number; rejected: number };
  items: readonly Intervention[];
}

export interface RiskPageData {
  generated_at: string;
  summary: { total: number; high: number; medium: number };
  items: readonly SyncTask[];
}

export interface ConsoleSettingsData {
  generated_at: string;
  environment: string;
  service: { host: string; port: number };
  feishu: FeishuStatus;
  llm: { configured: boolean; provider: string; model: string; origin: string };
  n8n: { configured: boolean; origin: string; callback_configured: boolean };
  storage: {
    database: string;
    database_exists: boolean;
    knowledge_directory: string;
    knowledge_directory_exists: boolean;
  };
  sources: readonly SourceStatus[];
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  fileName: string;
  category: string;
  description: string;
  updatedAt: string;
  size: number;
  chunks: number;
  tags: readonly string[];
  consumers: readonly string[];
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  routed_agent: string | null;
}
