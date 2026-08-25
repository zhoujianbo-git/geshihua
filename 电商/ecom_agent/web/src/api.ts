import type {
  AgentItem,
  AftersalePageData,
  ChatResponse,
  ConsoleSettingsData,
  DashboardOverview,
  KnowledgeDocument,
  ReconcilePageData,
  RiskPageData,
  SyncPageData,
  SyncTask,
} from "@/types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function apiUrl(path: string): string {
  const base = import.meta.env.VITE_API_BASE ?? "";
  return `${base}${path}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  if (init?.body) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(apiUrl(path), { ...init, headers });
  if (!response.ok) {
    let message = `请求失败（HTTP ${response.status}）`;
    try {
      const body = (await response.json()) as { detail?: string };
      message = body.detail || message;
    } catch {
      // 响应不是 JSON 时保留通用错误，避免把服务端 HTML 写入页面。
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as T;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(apiUrl("/api/health"));
    return response.ok;
  } catch {
    return false;
  }
}

export function getOverview(): Promise<DashboardOverview> {
  return request("/api/dashboard/overview");
}

export async function getAgents(): Promise<AgentItem[]> {
  const result = await request<{ items: AgentItem[] }>("/api/dashboard/agents");
  return result.items;
}

export async function getSyncTasks(): Promise<SyncTask[]> {
  const result = await request<{ items: SyncTask[] }>("/api/dashboard/sync-tasks");
  return result.items;
}

export function getSyncPage(): Promise<SyncPageData> {
  return request("/api/console/sync");
}

export function getReconcilePage(): Promise<ReconcilePageData> {
  return request("/api/console/reconcile");
}

export function getAftersalePage(): Promise<AftersalePageData> {
  return request("/api/console/aftersale");
}

export function getRiskPage(): Promise<RiskPageData> {
  return request("/api/console/risk");
}

export function getConsoleSettings(): Promise<ConsoleSettingsData> {
  return request("/api/console/settings");
}

export function decideIntervention(
  interventionId: string,
  approved: boolean,
  comment = "",
): Promise<{ item: import("@/types").Intervention }> {
  return request(`/api/console/aftersale/${encodeURIComponent(interventionId)}/decision`, {
    method: "POST",
    body: JSON.stringify({ approved, comment }),
  });
}

export async function getKnowledgeDocuments(): Promise<KnowledgeDocument[]> {
  const result = await request<{ items: KnowledgeDocument[] }>("/api/knowledge/documents");
  return result.items;
}

export async function uploadDocument(file: File): Promise<{ item: KnowledgeDocument }> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(apiUrl("/api/knowledge/documents"), { method: "POST", body: form });
  if (!response.ok) {
    let message = `上传失败（HTTP ${response.status}）`;
    try {
      const body = (await response.json()) as { detail?: string };
      message = body.detail || message;
    } catch {
      // 非 JSON 响应保留通用错误
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as { item: KnowledgeDocument };
}

export function deleteDocument(docId: string): Promise<{ deleted: boolean; id: string }> {
  return request(`/api/knowledge/documents/${encodeURIComponent(docId)}`, { method: "DELETE" });
}

export interface KnowledgeSearchResultItem {
  content: string;
  source: string;
  score: number;
}

export function searchKnowledge(query: string): Promise<{ query: string; results: KnowledgeSearchResultItem[] }> {
  return request("/api/knowledge/search", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}

export function sendChat(message: string, sessionId?: string): Promise<ChatResponse> {
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      session_id: sessionId,
      user_id: "console-web",
    }),
  });
}

export function deleteSession(sessionId: string): Promise<{ deleted: boolean; session_id: string }> {
  return request(`/api/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
}
