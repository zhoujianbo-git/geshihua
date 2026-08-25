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
    params: { q, top_k: topK },
    signal: abortSignal
  });
}

export function chatKnowledge(question, filterFile = null, abortSignal) {
  return request.post(
    "/v1/knowledge/chat",
    {
      question,
      filter_file: filterFile
    },
    { signal: abortSignal }
  );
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