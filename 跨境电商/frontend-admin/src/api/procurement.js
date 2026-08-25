import request from "../utils/request.js";

// ── 库存 API ───────────────────────────────────────

export function listInventory(sku = "") {
  return request.get("/api/v1/procurement/inventory", { params: { sku } });
}

export function addInventory(data) {
  return request.post("/api/v1/procurement/inventory", data);
}

export function updateInventory(sku, data) {
  return request.put(`/api/v1/procurement/inventory/${sku}`, data);
}

export function deleteInventory(sku) {
  return request.delete(`/api/v1/procurement/inventory/${sku}`);
}

export function batchImportInventory(records) {
  return request.post("/api/v1/procurement/inventory/import", records);
}

export function generateSuggestions() {
  return request.post("/api/v1/procurement/inventory/generate-suggestions");
}

// ── 采购建议 API ───────────────────────────────────

export function listSuggestions(status = "") {
  return request.get("/api/v1/procurement/suggestions", { params: { status } });
}

export function updateSuggestionStatus(suggestionId, status) {
  return request.put(`/api/v1/procurement/suggestions/${suggestionId}`, null, { params: { status } });
}

// ── 采购订单 API ────────────────────────────────────

export function createOrder(data) {
  return request.post("/api/v1/procurement/orders", data);
}

export function listOrders(status = "") {
  return request.get("/api/v1/procurement/orders", { params: { status } });
}

export function getOrder(orderId) {
  return request.get(`/api/v1/procurement/orders/${orderId}`);
}

export function updateOrderStatus(orderId, status) {
  return request.put(`/api/v1/procurement/orders/${orderId}/status`, null, { params: { status } });
}

export function deleteOrder(orderId) {
  return request.delete(`/api/v1/procurement/orders/${orderId}`);
}

// ── 供应商 API ────────────────────────────────────

export function listSuppliers() {
  return request.get("/api/v1/procurement/suppliers");
}

export function addSupplier(data) {
  return request.post("/api/v1/procurement/suppliers", data);
}

export function updateSupplier(id, data) {
  return request.put(`/api/v1/procurement/suppliers/${id}`, data);
}

export function deleteSupplier(id) {
  return request.delete(`/api/v1/procurement/suppliers/${id}`);
}

export function evaluateSupplier(id) {
  return request.get(`/api/v1/procurement/suppliers/${id}/evaluate`);
}

export function compareSuppliers(sku, quantity) {
  return request.post("/api/v1/procurement/suppliers/compare", { sku, quantity });
}

export function getSupplierLeadTime(id) {
  return request.get(`/api/v1/procurement/suppliers/${id}/lead-time`);
}

// ── 批次效期 API ────────────────────────────────────

export function listBatches(sku = "", status = "") {
  return request.get("/api/v1/procurement/batches", { params: { sku, status } });
}

export function addBatch(data) {
  return request.post("/api/v1/procurement/batches", data);
}

export function updateBatch(id, data) {
  return request.put(`/api/v1/procurement/batches/${id}`, data);
}

export function deleteBatch(id) {
  return request.delete(`/api/v1/procurement/batches/${id}`);
}

export function getExpiryWarnings() {
  return request.get("/api/v1/procurement/batches/expiry-warnings");
}

export function getClearanceSuggestions() {
  return request.get("/api/v1/procurement/batches/clearance-suggestions");
}

// ── 成本分析 API ────────────────────────────────────

export function getCostTrend(sku, days = 180) {
  return request.get(`/api/v1/procurement/cost/trend/${sku}`, { params: { days } });
}

export function getCostVolatility(sku) {
  return request.get(`/api/v1/procurement/cost/volatility/${sku}`);
}

export function getCostOptimization() {
  return request.get("/api/v1/procurement/cost/optimization");
}
