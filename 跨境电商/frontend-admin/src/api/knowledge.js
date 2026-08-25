import request from "../utils/request.js";

export const CATEGORIES = [
  { value: "platform_rules", label: "平台规则" },
  { value: "operation_sop", label: "运营 SOP" },
  { value: "customer_service_faq", label: "客服话术" },
  { value: "compliance_docs", label: "合规文档" },
  { value: "logistics_rules", label: "物流规则" },
  { value: "procurement_inventory", label: "采购库存" }
];

export function checkHealth() {
  return request.get("/health", { baseURL: "" });
}

export function uploadKnowledgeFile(file, category, onProgress) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("category", category);

  return request.post("/v1/knowledge/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120000,
    onUploadProgress: (progressEvent) => {
      if (!progressEvent.total) return;
      const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
      onProgress?.(percent);
    }
  });
}

export function syncKnowledge() {
  return request.post("/v1/knowledge/sync");
}

export function searchKnowledge(q, topK = 5, abortSignal) {
  return request.get("/v1/knowledge/search", {
    params: { q, top_k: topK, min_score: 0 },
    signal: abortSignal
  });
}

export function chatKnowledge(question, filterFile = null, abortSignal, filterCategory = null) {
  return request.post(
    "/v1/knowledge/chat",
    {
      question,
      filter_file: filterFile,
      filter_category: filterCategory
    },
    { signal: abortSignal }
  );
}

/**
 * 流式问答（SSE）：逐 token 回调
 * @param {string} question
 * @param {Function} onToken - 每收到一个 token 时调用 (tokenText)
 * @param {Function} onSources - 收到引用来源时调用 (sourcesArray)
 * @param {Function} onDone - 完成时调用 (meta)
 * @param {Function} onError - 出错时调用 (errorMsg)
 * @param {AbortSignal} abortSignal
 */
export async function chatKnowledgeStream(question, onToken, onSources, onDone, onError, abortSignal, filterCategory = null) {
  const token = localStorage.getItem("token");
  const resp = await fetch("/api/v1/knowledge/chat/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    },
    body: JSON.stringify({ question, filter_file: null, filter_category: filterCategory }),
    signal: abortSignal
  });

  if (!resp.ok) {
    const errData = await resp.json().catch(() => ({}));
    throw new Error(errData.msg || `请求失败 (${resp.status})`);
  }

  const contentType = resp.headers.get("content-type") || "";
  if (!contentType.includes("text/event-stream")) {
    const errData = await resp.json().catch(() => ({}));
    throw new Error(errData.msg || errData.message || "知识库问答接口没有返回流式数据，请检查登录状态或知识Agent服务");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split("\n");
    buffer = lines.pop() || "";  // 最后一行可能不完整，留待下次

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || !trimmed.startsWith("data: ")) continue;
      const payload = trimmed.slice(6);
      if (payload === "[DONE]") return;
      try {
        const evt = JSON.parse(payload);
        if (evt.type === "token") onToken(evt.data);
        else if (evt.type === "sources") onSources(evt.data);
        else if (evt.type === "done") onDone(evt.data);
        else if (evt.type === "error") onError(evt.data);
      } catch { /* ignore parse errors */ }
    }
  }
}

// 认证相关 API
export function login(username, password) {
  return request.post("/v1/knowledge/auth/login", {
    username,
    password
  });
}

export function register(username, password, displayName, role = "员工") {
  return request.post("/v1/knowledge/auth/register", {
    username,
    password,
    display_name: displayName,
    role
  });
}

export function getCurrentUser() {
  return request.get("/v1/knowledge/auth/me");
}

// 权限相关 API
export function requestPermission(targetCategory, dataScope, reason, expireHours = 24) {
  return request.post("/v1/knowledge/permission/request", {
    target_category: targetCategory,
    data_scope: dataScope,
    reason,
    expire_hours: expireHours
  });
}

export function approvePermission(requestId) {
  return request.post("/v1/knowledge/permission/approve", {
    request_id: requestId
  });
}

export function rejectPermission(requestId) {
  return request.post("/v1/knowledge/permission/reject", {
    request_id: requestId
  });
}

export function getPendingPermissions() {
  return request.get("/v1/knowledge/permission/pending");
}

export function getMyPermissions() {
  return request.get("/v1/knowledge/permission/my");
}

export function getMyCategories() {
  return request.get("/v1/knowledge/permission/my-categories");
}

// 操作记录 API
export function getOperationLogs(limit = 50, offset = 0) {
  return request.get("/v1/knowledge/operation-log", {
    params: { limit, offset }
  });
}
