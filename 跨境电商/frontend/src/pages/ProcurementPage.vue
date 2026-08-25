<script setup>
import { ref, computed, onMounted, onUnmounted, reactive } from "vue";
import * as XLSX from "xlsx";

// ── n8n 连接状态 ──
const n8nOnline = ref(false);
const n8nUrl = ref("http://localhost:5678");
const n8nWorkflowUrl = ref("");
const n8nLoading = ref(true);

async function checkN8nStatus() {
  n8nLoading.value = true;
  try {
    const res = await fetch("/api/v1/procurement/workflow/n8n-status");
    const json = await res.json();
    n8nOnline.value = json.data?.online || false;
    n8nUrl.value = json.data?.n8n_url || "http://localhost:5678";
    n8nWorkflowUrl.value = json.data?.workflow_editor_url || `${n8nUrl.value}/workflow`;
  } catch { n8nOnline.value = false; }
  n8nLoading.value = false;
}

onMounted(() => { checkN8nStatus(); setInterval(checkN8nStatus, 30000); });

function openN8nEditor() { window.open(n8nWorkflowUrl.value || `${n8nUrl.value}/workflow`, '_blank'); }

async function importWorkflow() {
  try {
    const res = await fetch("/api/v1/procurement/workflow/import", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "采购补货自动化工作流", nodes: [], connections: {}, settings: { executionOrder: "v1" } })
    });
    const json = await res.json();
    if (json.code === 200) alert(`工作流导入成功！ID: ${json.data?.id}`);
    else alert(`导入失败: ${json.message}`);
  } catch (e) { alert(`导入失败: ${e.message}`); }
}

// ── 触发工作流（带品类+商品筛选表单）──
const triggering = ref(false);
const triggerResult = ref("");
const showTriggerModal = ref(false);
const availableCategories = ref([]);
const selectedCategories = ref([]);
const safetyDays = ref(7);
const allProducts = ref([]);        // 所有商品 [{sku, name, category, current_stock, safety_stock}]
const selectedSkus = ref([]);       // 选中的SKU列表
const productSearch = ref("");      // 商品搜索关键词

async function openTriggerModal() {
  if (!n8nOnline.value) { alert("n8n 未启动，无法触发工作流"); return; }
  // 加载飞书多维表格任务
  loadBitableTasks();
  useBitableTask.value = false;
  selectedBitableTaskId.value = null;
  textFilterInput.value = "";
  // 从库存数据加载品类 + 商品列表
  try {
    const invRes = await fetch("/api/v1/procurement/inventory");
    const invJson = await invRes.json();
    const cats = new Set();
    const products = [];
    (invJson.data || []).forEach(item => {
      if (item.category) cats.add(item.category);
      products.push({
        sku: item.sku,
        name: item.name || item.sku,
        category: item.category || '未分类',
        current_stock: item.current_stock || 0,
        safety_stock: item.safety_stock || 0,
        need_restock: (item.current_stock || 0) < (item.safety_stock || 0)
      });
    });
    availableCategories.value = [...cats].sort();
    allProducts.value = products;
  } catch {
    availableCategories.value = ["护肤品", "精华液", "面膜", "彩妆", "身体护理", "香氛", "包材"];
    allProducts.value = [];
  }
  selectedCategories.value = [];
  selectedSkus.value = [];
  productSearch.value = "";
  safetyDays.value = 7;
  showTriggerModal.value = true;
}

function toggleCategory(cat) {
  const idx = selectedCategories.value.indexOf(cat);
  if (idx >= 0) selectedCategories.value.splice(idx, 1);
  else selectedCategories.value.push(cat);
  // 选择品类时自动勾选该品类下所有需补货的商品
  const catProducts = allProducts.value.filter(p => p.category === cat && p.need_restock);
  catProducts.forEach(p => {
    const hasIt = selectedSkus.value.includes(p.sku);
    if (idx < 0 && !hasIt) selectedSkus.value.push(p.sku);   // 选中品类时勾选
    else if (idx >= 0 && hasIt) {
      const i = selectedSkus.value.indexOf(p.sku);
      if (i >= 0) selectedSkus.value.splice(i, 1);            // 取消品类时取消
    }
  });
}

function toggleProduct(sku) {
  const idx = selectedSkus.value.indexOf(sku);
  if (idx >= 0) selectedSkus.value.splice(idx, 1);
  else selectedSkus.value.push(sku);
}

function selectAllCategories() {
  selectedCategories.value = [...availableCategories.value];
  selectedSkus.value = allProducts.value.filter(p => p.need_restock).map(p => p.sku);
}

function clearAllCategories() {
  selectedCategories.value = [];
  selectedSkus.value = [];
}

function selectRestockOnly() {
  selectedSkus.value = allProducts.value.filter(p => p.need_restock).map(p => p.sku);
}

const filteredProducts = computed(() => {
  const q = productSearch.value.trim().toLowerCase();
  if (!q) return allProducts.value.filter(p => p.need_restock);
  return allProducts.value.filter(p =>
    (p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q)) && p.need_restock
  );
});

async function triggerWorkflow() {
  showTriggerModal.value = false;
  triggering.value = true;
  const cats = selectedCategories.value;
  const skus = selectedSkus.value;
  const catDesc = cats.length ? `品类: ${cats.join('、')}` : '全品类';
  const skuDesc = skus.length ? `，指定${skus.length}个SKU` : '';
  const textDesc = textFilterInput.value ? `，文本: ${textFilterInput.value.substring(0,20)}...` : '';
  triggerResult.value = `⏳ 正在触发工作流（${catDesc}${skuDesc}${textDesc}），AI 分析库存中（约 10 秒）...`;

  // 如果有飞书任务，先标记为已处理
  if (selectedBitableTaskId.value) {
    try {
      await fetch("/api/v1/procurement/bitable/mark-processed", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: selectedBitableTaskId.value, review_id: "" })
      });
    } catch {}
  }

  try {
    const payload = {
      category_list: cats,
      sku_list: skus,
      goods_type: "old",
      safety_stock_days: safetyDays.value,
      text_filter: textFilterInput.value || ""  // 文本筛选条件
    };
    const res = await fetch("/api/v1/procurement/workflow/trigger", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const json = await res.json();
    if (json.code === 200) {
      const data = json.data || {};
      if (data.review_id) {
        let msg = `✅ 审核单 ${data.review_id} 已生成！共 ${data.item_count} 条建议，总量 ${data.total_qty} 件`;
        if (data.text_filter_applied) {
          msg += `\n📝 已应用 ${data.text_applied_count} 条文本指令`;
          if (data.text_skipped_count > 0) {
            msg += `，其中 ${data.text_skipped_count} 条标记为不采购`;
          }
        }
        triggerResult.value = msg;
      } else {
        triggerResult.value = "✅ " + (json.message || "工作流已触发，请稍后刷新查看");
      }
      setTimeout(() => { loadExecutions(); loadReviews(); }, 2000);
    } else {
      triggerResult.value = "❌ 触发失败: " + (json.msg || json.message || "未知错误");
    }
  } catch (e) {
    triggerResult.value = "❌ 触发失败: " + e.message;
  }
  triggering.value = false;
  setTimeout(() => { triggerResult.value = ""; }, 12000);
}

// ── Tab 状态 ──
const activeTab = ref("inventory");
const tabs = [
  { key: "inventory", label: "库存管理" },
  { key: "review", label: "人工审核" },
  { key: "records", label: "采购记录" },
  { key: "finance", label: "财务台账" },
  { key: "history", label: "执行历史" }
];

// ── 财务台账数据 ──
const financeSubTab = ref("inbox");
const financeLoading = ref(false);
const financeInbox = ref([]);
const financePayments = ref([]);
const financeLedger = ref([]);

async function loadFinanceInbox() {
  financeLoading.value = true;
  try {
    const res = await fetch("/api/v1/finance/inbox?limit=50");
    const json = await res.json();
    financeInbox.value = (json.data || []).map(r => ({
      ...r,
      display_status: ({received:'已接收',budget_checked:'已校验',reviewing:'审核中',approved:'已通过',rejected:'已驳回',paid:'已拨款',archived:'已归档'})[r.status] || r.status
    }));
  } catch (e) { console.error('加载财务收件箱失败:', e); }
  financeLoading.value = false;
}

async function loadFinancePayments() {
  financeLoading.value = true;
  try {
    const res = await fetch("/api/v1/finance/payments?limit=50");
    const json = await res.json();
    financePayments.value = json.data || [];
  } catch (e) { console.error('加载拨款记录失败:', e); }
  financeLoading.value = false;
}

async function loadFinanceLedger() {
  financeLoading.value = true;
  try {
    const res = await fetch("/api/v1/finance/ledger?limit=100");
    const json = await res.json();
    financeLedger.value = json.data || [];
  } catch (e) { console.error('加载记账凭证失败:', e); }
  financeLoading.value = false;
}

function switchFinanceSubTab(tab) {
  financeSubTab.value = tab;
  if (tab === 'inbox') loadFinanceInbox();
  else if (tab === 'payments') loadFinancePayments();
  else if (tab === 'ledger') loadFinanceLedger();
}

const inboxStatusLabel = {received:'已接收',budget_checked:'已校验',reviewing:'审核中',approved:'已通过',rejected:'已驳回',paid:'已拨款',archived:'已归档'};
const inboxStatusColor = {received:'#64748b',budget_checked:'#2563eb',reviewing:'#d9a86c',approved:'#14786c',rejected:'#c45757',paid:'#16a34a',archived:'#94a3b8'};

// ── 飞书多维表格任务 ──
const bitableTasks = ref([]);
const bitableLoading = ref(false);
const useBitableTask = ref(false);  // 是否使用飞书任务作为筛选条件
const selectedBitableTaskId = ref(null);
const textFilterInput = ref("");  // 文本筛选条件（合并后的）

async function loadBitableTasks(showAll = false) {
  bitableLoading.value = true;
  try {
    const todayParam = showAll ? 'false' : 'true';
    const res = await fetch(`/api/v1/procurement/bitable/tasks?status=pending&limit=10&today_only=${todayParam}`);
    const json = await res.json();
    bitableTasks.value = json.data || [];
  } catch (e) { console.error('加载飞书任务失败:', e); }
  bitableLoading.value = false;
}

function selectBitableTask(task) {
  selectedBitableTaskId.value = task.id;
  textFilterInput.value = task.task_content;
}

// ── 库存数据 ──
const skuFilter = ref("");
const categoryFilter = ref("");
const warehouseFilter = ref("");
const inventoryData = ref([
  { sku: "TONER-CICA-150ML", name: "积雪草舒缓爽肤水 150ml", category: "护肤品", current_stock: 120, in_transit: 50, safety_stock: 500, warehouse: "广州白云仓", unit_cost: 18.50 },
  { sku: "SERUM-HA-30ML", name: "玻尿酸精华液 30ml", category: "精华液", current_stock: 850, in_transit: 0, safety_stock: 600, warehouse: "广州白云仓", unit_cost: 32.00 },
  { sku: "MASK-VITAMIN-C", name: "维C亮白面膜 5片装", category: "面膜", current_stock: 200, in_transit: 300, safety_stock: 800, warehouse: "广州白云仓", unit_cost: 12.80 },
  { sku: "CREAM-RETINOL-50ML", name: "视黄醇抗皱面霜 50ml", category: "护肤品", current_stock: 430, in_transit: 0, safety_stock: 400, warehouse: "深圳宝安仓", unit_cost: 45.00 },
  { sku: "LIPSTICK-MATTE-01", name: "哑光口红 #01 正红色", category: "彩妆", current_stock: 65, in_transit: 100, safety_stock: 300, warehouse: "义乌仓", unit_cost: 22.50 },
  { sku: "EYESHADOW-PALETTE-12", name: "12色大地眼影盘", category: "彩妆", current_stock: 380, in_transit: 0, safety_stock: 350, warehouse: "义乌仓", unit_cost: 38.00 },
  { sku: "SUNSCREEN-SPF50-60ML", name: "SPF50防晒霜 60ml", category: "护肤品", current_stock: 1200, in_transit: 0, safety_stock: 1000, warehouse: "广州白云仓", unit_cost: 25.00 },
  { sku: "BODY-LOTION-SHEA-250ML", name: "乳木果身体乳 250ml", category: "身体护理", current_stock: 90, in_transit: 200, safety_stock: 400, warehouse: "义乌仓", unit_cost: 15.00 },
  { sku: "HAND-CREAM-ROSE-75ML", name: "玫瑰护手霜 75ml", category: "身体护理", current_stock: 560, in_transit: 0, safety_stock: 500, warehouse: "义乌仓", unit_cost: 8.50 },
  { sku: "ESSENCE-NIACINAMIDE-30ML", name: "烟酰胺美白精华 30ml", category: "精华液", current_stock: 50, in_transit: 0, safety_stock: 500, warehouse: "广州白云仓", unit_cost: 28.00 },
  { sku: "BOTTLE-PUMP-30ML", name: "30ml按压泵瓶（包材）", category: "包材", current_stock: 5000, in_transit: 0, safety_stock: 3000, warehouse: "深圳宝安仓", unit_cost: 1.20 },
  { sku: "BOX-GIFT-SET-A", name: "A款礼盒外包装（包材）", category: "包材", current_stock: 180, in_transit: 0, safety_stock: 500, warehouse: "深圳宝安仓", unit_cost: 6.50 },
  { sku: "PERFUME-FLORAL-50ML", name: "花香调香水 50ml", category: "香氛", current_stock: 220, in_transit: 0, safety_stock: 200, warehouse: "广州白云仓", unit_cost: 55.00 }
]);
const filteredInventory = computed(() => {
  return inventoryData.value.filter(item => {
    if (skuFilter.value && !item.sku.toLowerCase().includes(skuFilter.value.toLowerCase()) && !item.name.includes(skuFilter.value)) return false;
    if (categoryFilter.value && item.category !== categoryFilter.value) return false;
    if (warehouseFilter.value && item.warehouse !== warehouseFilter.value) return false;
    return true;
  });
});
const categories = computed(() => [...new Set(inventoryData.value.map(i => i.category))]);
const warehouses = computed(() => [...new Set(inventoryData.value.map(i => i.warehouse))]);
function getGap(item) {
  const effective = item.current_stock + item.in_transit;
  return effective < item.safety_stock ? item.safety_stock - effective : 0;
}

// ── 采购记录（从后端 API 加载）──
const recordStatusFilter = ref("");
const recordsLoading = ref(false);
const procurementRecords = ref([]);

async function loadProcurementRecords() {
  recordsLoading.value = true;
  try {
    const params = new URLSearchParams();
    if (recordStatusFilter.value) params.set("status", recordStatusFilter.value);
    params.set("limit", "100");
    const res = await fetch(`/api/v1/procurement/finance/records?${params}`);
    const json = await res.json();
    if (json.code === 200) {
      procurementRecords.value = (json.data || []).map(r => ({
        ...r,
        trigger: r.trigger_type === 'manual' ? '手动触发' : '自动定时',
        source: r.feishu_synced ? '飞书已同步' : '系统生成',
        display_status: r.approval_status === 'approved' ? '审批通过' : r.approval_status
      }));
    }
  } catch (e) { console.error('加载采购记录失败:', e); }
  recordsLoading.value = false;
}
onMounted(loadProcurementRecords);

const filteredRecords = computed(() => procurementRecords.value);

// 按批次（review_id）聚合采购记录
const batchList = computed(() => {
  const groups = {};
  for (const r of procurementRecords.value) {
    const key = r.review_id || 'unknown';
    if (!groups[key]) {
      groups[key] = {
        review_id: key,
        items: [],
        total_qty: 0,
        total_cost: 0,
        approver: r.approver || '—',
        approval_status: r.approval_status,
        trigger_type: r.trigger_type,
        created_at: r.created_at,
        expanded: false
      };
    }
    groups[key].items.push(r);
    groups[key].total_qty += r.quantity || 0;
    groups[key].total_cost += r.total_cost || 0;
  }
  return Object.values(groups).sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
});

function toggleBatch(reviewId) {
  const batch = batchList.value.find(b => b.review_id === reviewId);
  if (batch) batch.expanded = !batch.expanded;
}
const recordStatusLabels = { pending: "待审批", approved: "审批通过", completed: "已完成", ordered: "已下单", rejected: "已拒绝" };
const recordStatusColors = { pending: "#d9a86c", approved: "#14786c", completed: "#14786c", ordered: "#2563eb", rejected: "#c45757" };

// ── 执行历史 ──
const runHistory = ref([]);
const historyLoading = ref(false);
async function loadExecutions() {
  historyLoading.value = true;
  try {
    const res = await fetch("/api/v1/procurement/workflow/list");
    const json = await res.json();
    const workflows = json.data || [];
    if (workflows.length > 0) {
      const wfId = workflows[0].id;
      const histRes = await fetch(`/api/v1/procurement/workflow/${wfId}/executions?limit=20`);
      const histJson = await histRes.json();
      runHistory.value = (histJson.data || []).map(e => {
        const st = e.status || (e.finished ? 'success' : 'running');
        return {
          id: (e.id || '').substring(0, 8) || "—",
          trigger: e.mode === "webhook" ? "手动触发" : "自动定时",
          time: e.startedAt ? new Date(e.startedAt).toLocaleString("zh-CN") : "—",
          status: st === "success" ? "success" : (st === "running" || st === "waiting" || st === "new") ? "running" : "error",
          stoppedAt: e.stoppedAt ? new Date(e.stoppedAt).toLocaleString("zh-CN") : ""
        };
      });
    }
  } catch { /* n8n 不可用 */ }
  historyLoading.value = false;
}
onMounted(loadExecutions);

// ── 人工审核 ──
// 列表默认显示已处理记录（approved/rejected），待审核由轮询自动弹窗
const reviewStatusFilter = ref("processed");
const reviewList = ref([]);
const reviewLoading = ref(false);
const reviewDetail = ref(null);
const reviewDetailLoading = ref(false);
const showReviewDialog = ref(false);
const reviewApprover = ref("采购主管");
const reviewApproverOptions = ["采购主管"];
const reviewComment = ref("");
const approving = ref(false);
const rejecting = ref(false);
const showRejectReason = ref(false);
const rejectReason = ref("");
const autoPopNotice = ref("");  // 自动弹窗提示

// 已处理的待审核ID集合（避免重复弹窗）
const seenPendingIds = ref(new Set());
let pollTimer = null;

async function loadReviews() {
  reviewLoading.value = true;
  try {
    // 列表只请求已处理状态（approved + rejected）
    const status = reviewStatusFilter.value === "processed" ? "all" : reviewStatusFilter.value;
    const res = await fetch(`/api/v1/procurement/review/list?status=${status}`);
    const json = await res.json();
    const all = json.data || [];
    // 列表过滤掉 pending（pending 由自动弹窗处理）
    reviewList.value = all.filter(r => r.status !== "pending");
  } catch { reviewList.value = []; }
  reviewLoading.value = false;
}
onMounted(loadReviews);

// 轮询检测新的待审核记录，自动弹出
async function pollPendingReviews() {
  if (showReviewDialog.value) return;  // 弹窗打开时不轮询
  try {
    const res = await fetch("/api/v1/procurement/review/list?status=pending");
    const json = await res.json();
    const pendingList = json.data || [];
    for (const r of pendingList) {
      if (!seenPendingIds.value.has(r.review_id)) {
        seenPendingIds.value.add(r.review_id);
        autoPopNotice.value = `检测到新的审核单：${r.review_id}，正在自动打开...`;
        setTimeout(() => { autoPopNotice.value = ""; }, 4000);
        await openReviewDetail(r.review_id);
        return;  // 一次只弹一个
      }
    }
  } catch { /* ignore */ }
}

onMounted(() => {
  // 初始加载所有 pending 到 seen 集合（不自动弹已有的旧记录）
  (async () => {
    try {
      const res = await fetch("/api/v1/procurement/review/list?status=pending");
      const json = await res.json();
      (json.data || []).forEach(r => seenPendingIds.value.add(r.review_id));
    } catch {}
  })();
  // 每5秒轮询一次
  pollTimer = setInterval(pollPendingReviews, 5000);
});

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer);
});

async function openReviewDetail(reviewId) {
  reviewDetailLoading.value = true;
  showReviewDialog.value = true;
  reviewComment.value = "";
  showRejectReason.value = false;
  rejectReason.value = "";
  try {
    const res = await fetch(`/api/v1/procurement/review/detail/${reviewId}`);
    const json = await res.json();
    if (json.code === 200) {
      reviewDetail.value = json.data;
      if (reviewDetail.value?.items) {
        reviewDetail.value.items.forEach(item => {
          item.editable_qty = item.human_modified_qty || item.ai_suggested_qty;
        });
      }
    } else { reviewDetail.value = null; }
  } catch { reviewDetail.value = null; }
  reviewDetailLoading.value = false;
}

function closeReviewDialog() {
  showReviewDialog.value = false;
  reviewDetail.value = null;
  showRejectReason.value = false;
  // 关闭后刷新列表
  loadReviews();
  loadExecutions();
}

// ── AI 结构化采购建议 ──
const aiRecommendation = computed(() => {
  if (!reviewDetail.value?.items || !reviewDetail.value.items.length) return null;
  const items = reviewDetail.value.items;
  const totalQty = items.reduce((s, i) => s + (i.editable_qty || i.ai_suggested_qty), 0);

  // 按品类分组
  const catMap = {};
  items.forEach(i => {
    if (!catMap[i.category]) catMap[i.category] = { items: [], qty: 0, urgency: 0 };
    const days = (i.current_stock && i.daily_sales_avg > 0) ? i.current_stock / i.daily_sales_avg : 999;
    catMap[i.category].items.push({ ...i, days });
    catMap[i.category].qty += (i.editable_qty || i.ai_suggested_qty);
    catMap[i.category].urgency = Math.max(catMap[i.category].urgency, 1 / (days || 1));
  });
  const categories = Object.entries(catMap)
    .map(([name, d]) => ({
      name, count: d.items.length, qty: d.qty,
      pct: Math.round(d.qty / totalQty * 100),
      avgDays: Math.round(d.items.reduce((s, i) => s + i.days, 0) / d.items.length * 10) / 10,
      items: d.items
    }))
    .sort((a, b) => b.pct - a.pct);

  // 紧急补货（可售 < 3天）
  const urgentItems = items
    .map(i => ({ ...i, days: (i.current_stock && i.daily_sales_avg > 0) ? Math.round(i.current_stock / i.daily_sales_avg * 10) / 10 : 999 }))
    .filter(i => i.days < 3)
    .sort((a, b) => a.days - b.days);

  // 库存冗余（可售 > 20天）
  const riskItems = items
    .map(i => ({ ...i, days: (i.current_stock && i.daily_sales_avg > 0) ? Math.round(i.current_stock / i.daily_sales_avg * 10) / 10 : 999 }))
    .filter(i => i.days > 20)
    .sort((a, b) => b.days - a.days);

  // 整体策略
  const avgDays = items.reduce((s, i) => {
    const d = (i.current_stock && i.daily_sales_avg > 0) ? i.current_stock / i.daily_sales_avg : 0;
    return s + d;
  }, 0) / items.length;

  let strategy = "保供优先";
  if (urgentItems.length > items.length * 0.5) strategy = "紧急保供 — 多品类库存告急，建议立即启动采购";
  else if (urgentItems.length >= 3) strategy = "保供优先 + 分批补货 — 重点品类库存紧张，优先保障高周转品";
  else if (riskItems.length > urgentItems.length) strategy = "谨慎补货 — 多数品类库存充足，建议控制增量";

  return { totalQty, categories, urgentItems, riskItems, avgDays: Math.round(avgDays * 10) / 10, strategy, skuCount: items.length };
});

// 下载真正的 Excel (.xlsx) 文件
function downloadReviewExcel() {
  if (!reviewDetail.value?.items) return;
  const items = reviewDetail.value.items;

  const wsData = [
    ["SKU", "商品名称", "分类", "当前库存", "在途库存", "安全库存", "日均销量", "可售天数", "AI建议采购量", "最终采购量", "建议理由"]
  ];
  items.forEach(i => {
    const sellDays = (i.current_stock && i.daily_sales_avg) ? Math.round(i.current_stock / i.daily_sales_avg) : "";
    wsData.push([
      i.sku, i.sku_name, i.category,
      i.current_stock, i.in_transit || 0, i.safety_stock, i.daily_sales_avg,
      sellDays, i.ai_suggested_qty, i.editable_qty || i.ai_suggested_qty, i.reason || ""
    ]);
  });
  // 添加汇总行
  const totalQty = items.reduce((s, i) => s + (i.editable_qty || i.ai_suggested_qty), 0);
  wsData.push([]);
  wsData.push(["", "", "", "", "", "", "", "", "总采购量：", totalQty, ""]);

  const wb = XLSX.utils.book_new();
  const ws = XLSX.utils.aoa_to_sheet(wsData);
  // 设置列宽
  ws["!cols"] = [
    {wch:22},{wch:28},{wch:10},{wch:10},{wch:10},{wch:10},{wch:10},{wch:10},{wch:14},{wch:12},{wch:40}
  ];
  XLSX.utils.book_append_sheet(wb, ws, "审核明细");
  const filename = `审核明细_${reviewDetail.value.review_id}.xlsx`;
  XLSX.writeFile(wb, filename);
}

async function approveReview() {
  if (!reviewDetail.value || approving.value) return;
  approving.value = true;
  const modifications = {};
  reviewDetail.value.items.forEach(item => {
    if (item.editable_qty !== item.ai_suggested_qty) {
      modifications[item.sku] = item.editable_qty;
    }
  });
  try {
    const res = await fetch("/api/v1/n8n/webhook/review-callback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        review_id: reviewDetail.value.review_id, status: "approved",
        approver: reviewApprover.value, modifications, comment: reviewComment.value
      })
    });
    const json = await res.json();
    if (json.code === 200) {
      const d = json.data || {};
      const feishu = d.feishu_result;
      const budget = d.budget_check;
      const po = d.purchase_order;
      let msg = "✅ 审批通过！\n";
      if (budget) msg += (budget.passed ? "✅" : "⚠️") + " 预算校验：" + (budget.message || '') + "\n";
      if (po) msg += "📋 采购单号：" + po.purchase_order_id + "（共 " + po.records_count + " 条，¥" + po.total_cost?.toLocaleString() + "）\n";
      if (feishu?.code === 200) msg += "📨 飞书通知已发送\n";
      else if (feishu?.msg) msg += "⚠️ 飞书通知: " + feishu.msg + "\n";
      msg += "\n状态已更新为「审批通过 - 采购单已生成，财务复核中」";
      alert(msg);
      closeReviewDialog();
      loadProcurementRecords();  // 刷新采购记录
    } else { alert("审批失败: " + json.msg); }
  } catch (e) { alert("审批失败: " + e.message); }
  finally { approving.value = false; }
}

async function rejectReview() {
  if (!reviewDetail.value || rejecting.value) return;
  if (!showRejectReason.value) {
    showRejectReason.value = true;
    return;
  }
  if (!rejectReason.value.trim()) { alert("请输入驳回原因"); return; }
  rejecting.value = true;
  
  // 收集审核人修改的 SKU 数量（与 AI 建议不同的）
  const modifications = {};
  if (reviewDetail.value.items) {
    reviewDetail.value.items.forEach(item => {
      if (item.editable_qty !== item.ai_suggested_qty) {
        modifications[item.sku] = item.editable_qty;
      }
    });
  }
  
  try {
    const res = await fetch("/api/v1/n8n/webhook/review-callback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        review_id: reviewDetail.value.review_id, status: "rejected",
        approver: reviewApprover.value, modifications,
        comment: rejectReason.value
      })
    });
    const json = await res.json();
    if (json.code === 200) {
      const retrigger = json.data?.retrigger_result;
      let msg = "✅ 已驳回！\n";
      msg += "驳回原因：" + rejectReason.value + "\n";
      if (Object.keys(modifications).length > 0) {
        msg += "\n📝 已附带 " + Object.keys(modifications).length + " 项修改建议：\n";
        Object.entries(modifications).forEach(([sku, qty]) => {
          msg += "  • " + sku + " → " + qty + " 件\n";
        });
      }
      if (retrigger?.new_review_id) {
        msg += "\n🔄 已自动重新触发工作流\n";
        msg += "📋 新审核单：" + retrigger.new_review_id + "\n";
        msg += "   共 " + retrigger.suggestion_count + " 条建议，总量 " + retrigger.total_qty + " 件";
      } else if (retrigger?.message) {
        msg += "\n🔄 " + retrigger.message;
      }
      alert(msg);
      closeReviewDialog();
      // 延迟刷新，等新审核单生成
      setTimeout(() => { loadReviews(); loadExecutions(); }, 3000);
    } else { alert("操作失败: " + json.msg); }
  } catch (e) { alert("操作失败: " + e.message); }
  finally { rejecting.value = false; }
}

const reviewStatusLabelMap = { pending: "待审核", approved: "已通过", rejected: "已拒绝" };
const reviewStatusColorMap = { pending: "#d9a86c", approved: "#14786c", rejected: "#c45757" };
</script>

<template>
  <div class="biz-page">
    <!-- ════════ 顶部：采购补货自动化工作流 ════════ -->
    <section class="biz-top">
      <div class="top-header">
        <div class="top-title">
          <h3>采购补货自动化工作流</h3>
          <span class="n8n-badge" :class="{ online: n8nOnline }">
            {{ n8nLoading ? '检测中...' : n8nOnline ? 'n8n 在线' : 'n8n 离线' }}
          </span>
        </div>
        <div class="top-actions">
          <button class="btn-s btn-green" @click="openTriggerModal" :disabled="!n8nOnline || triggering">{{ triggering ? '⏳ 触发中...' : '▶️ 触发工作流' }}</button>
          <button class="btn-s btn-outline" @click="checkN8nStatus">🔄 刷新状态</button>
          <button class="btn-s btn-outline" @click="importWorkflow" :disabled="!n8nOnline">📥 导入工作流</button>
          <button class="btn-s btn-blue" @click="openN8nEditor" :disabled="!n8nOnline">🔗 打开 n8n 编辑器</button>
        </div>
      </div>
      <Transition name="fade">
        <div v-if="triggerResult" class="trigger-result" :class="{ success: triggerResult.startsWith('✅'), error: triggerResult.startsWith('❌') }">{{ triggerResult }}</div>
      </Transition>
      <div v-if="!n8nOnline && !n8nLoading" class="n8n-offline-banner">
        <div class="offline-icon">⚠️</div>
        <div class="offline-text">
          <strong>n8n 工作流引擎未启动</strong>
          <p>请先启动 n8n：运行 <code>.venv\Scripts\python start_agents.py</code> 一键启动所有服务</p>
        </div>
        <button class="btn-s btn-blue" @click="checkN8nStatus">重新检测</button>
      </div>
      <div v-if="n8nOnline" class="n8n-iframe-wrap">
        <iframe :src="n8nWorkflowUrl || `${n8nUrl}/workflow`" class="n8n-iframe" frameborder="0" allowfullscreen></iframe>
      </div>
    </section>

    <!-- ════════ 底部：采购库存模块 ════════ -->
    <section class="biz-bottom">
      <div class="bottom-header">
        <h3>采购库存</h3>
        <span class="left-subtitle">实时库存与补货管理</span>
        <!-- 自动弹窗提示 -->
        <Transition name="fade">
          <span v-if="autoPopNotice" class="auto-pop-notice">🔔 {{ autoPopNotice }}</span>
        </Transition>
      </div>
      <div class="tabs">
        <button v-for="tab in tabs" :key="tab.key" class="tab-btn" :class="{ active: activeTab === tab.key }" @click="activeTab = tab.key">{{ tab.label }}</button>
      </div>

      <!-- 库存管理 Tab -->
      <div v-if="activeTab === 'inventory'" class="tab-content">
        <div class="filter-bar">
          <input v-model="skuFilter" class="input" placeholder="搜索 SKU / 名称" />
          <select v-model="categoryFilter" class="input"><option value="">全部类目</option><option v-for="c in categories" :key="c" :value="c">{{ c }}</option></select>
          <select v-model="warehouseFilter" class="input"><option value="">全部仓库</option><option v-for="w in warehouses" :key="w" :value="w">{{ w }}</option></select>
        </div>
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr><th>SKU</th><th>商品名称</th><th>分类</th><th>库存</th><th>在途</th><th>安全</th><th>缺口</th><th>仓库</th><th>成本</th></tr></thead>
            <tbody>
              <tr v-for="item in filteredInventory" :key="item.sku" :class="{ 'row-warn': getGap(item) > 0 }">
                <td><code>{{ item.sku }}</code></td>
                <td class="cell-name">{{ item.name }}</td>
                <td><span class="tag">{{ item.category }}</span></td>
                <td :class="{ 'text-red': item.current_stock < item.safety_stock }">{{ item.current_stock }}</td>
                <td>{{ item.in_transit }}</td>
                <td>{{ item.safety_stock }}</td>
                <td><strong v-if="getGap(item) > 0" class="text-red">{{ getGap(item) }}</strong><span v-else class="text-gray">0</span></td>
                <td>{{ item.warehouse }}</td>
                <td>¥{{ item.unit_cost.toFixed(2) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="table-footer">共 {{ filteredInventory.length }} 条记录</div>
      </div>

      <!-- 人工审核 Tab（只显示已处理记录） -->
      <div v-if="activeTab === 'review'" class="tab-content">
        <div class="filter-bar">
          <select v-model="reviewStatusFilter" class="input" @change="loadReviews">
            <option value="processed">已处理</option>
            <option value="approved">已通过</option>
            <option value="rejected">已拒绝</option>
            <option value="all">全部（含待审核）</option>
          </select>
          <button class="btn-xs-refresh" @click="loadReviews">🔄 刷新</button>
          <span class="review-hint">💡 新的待审核记录会自动弹窗，无需手动刷新</span>
        </div>
        <div v-if="reviewLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll">
          <table class="data-table">
            <thead><tr><th>批次ID</th><th>状态</th><th>SKU数</th><th>建议总量</th><th>触发</th><th>时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="r in reviewList" :key="r.review_id">
                <td><code>{{ r.review_id }}</code></td>
                <td><span class="badge-o" :style="{ color: reviewStatusColorMap[r.status], borderColor: reviewStatusColorMap[r.status] }">{{ reviewStatusLabelMap[r.status] || r.status }}</span></td>
                <td>{{ r.suggestion_count }}</td>
                <td>{{ r.total_suggested_qty?.toLocaleString() }} 件</td>
                <td><span class="tag">{{ r.trigger_type === 'manual' ? '手动' : '定时' }}</span></td>
                <td class="text-gray">{{ r.created_at?.replace('T',' ').substring(0,16) }}</td>
                <td><button class="btn-xs-detail" @click="openReviewDetail(r.review_id)">{{ r.status === 'pending' ? '审核' : '查看' }}</button></td>
              </tr>
            </tbody>
          </table>
          <div v-if="!reviewList.length" class="history-empty">
            <p>暂无已处理的审核记录</p>
            <small>审核通过后记录将显示在此处。新的待审核会自动弹窗通知。</small>
          </div>
        </div>
        <div class="table-footer">共 {{ reviewList.length }} 条记录</div>
      </div>

      <!-- 采购记录 Tab -->
      <div v-if="activeTab === 'records'" class="tab-content">
        <div class="filter-bar">
          <select v-model="recordStatusFilter" class="input" @change="loadProcurementRecords"><option value="">全部状态</option><option value="approved">审批通过</option><option value="completed">已完成</option><option value="ordered">已下单</option><option value="rejected">已拒绝</option></select>
          <button class="btn-xs-refresh" @click="loadProcurementRecords">🔄 刷新</button>
          <span class="review-hint">💡 审核通过后自动生成采购记录，点击「详情」查看批次商品明细</span>
        </div>
        <div v-if="recordsLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll">
          <table class="data-table">
            <thead><tr><th>采购批次</th><th>商品数</th><th>总数量</th><th>总金额</th><th>审批状态</th><th>审批人</th><th>创建时间</th><th>操作</th></tr></thead>
            <tbody>
              <template v-for="batch in batchList" :key="batch.review_id">
                <tr class="batch-row" @click="toggleBatch(batch.review_id)" style="cursor:pointer">
                  <td><code style="color:#2563eb;font-weight:600">{{ batch.review_id }}</code></td>
                  <td><strong>{{ batch.items.length }}</strong> 个 SKU</td>
                  <td><strong>{{ batch.total_qty.toLocaleString() }}</strong> 件</td>
                  <td><strong style="color:#14786c">¥{{ batch.total_cost.toLocaleString() }}</strong></td>
                  <td><span class="badge-o" :style="{ color: recordStatusColors[batch.approval_status], borderColor: recordStatusColors[batch.approval_status] }">{{ recordStatusLabels[batch.approval_status] || batch.approval_status }}</span></td>
                  <td>{{ batch.approver }}</td>
                  <td class="text-gray">{{ batch.created_at?.replace('T',' ').substring(0,16) }}</td>
                  <td><button class="btn-xs-detail" @click.stop="toggleBatch(batch.review_id)">{{ batch.expanded ? '收起 ▲' : '详情 ▼' }}</button></td>
                </tr>
                <!-- 展开的商品明细 -->
                <tr v-if="batch.expanded" v-for="r in batch.items" :key="r.record_id" class="detail-row">
                  <td style="padding-left:32px"><code style="font-size:11px;color:#999">{{ r.record_id }}</code></td>
                  <td><code>{{ r.sku }}</code></td>
                  <td class="cell-name">{{ r.sku_name }}</td>
                  <td><span class="tag">{{ r.category }}</span></td>
                  <td><strong>{{ r.quantity }}</strong></td>
                  <td>¥{{ r.unit_cost?.toFixed(2) || '—' }}</td>
                  <td><strong style="color:#14786c">¥{{ r.total_cost?.toLocaleString() || '—' }}</strong></td>
                  <td><span class="text-gray">{{ r.supplier || '—' }}</span></td>
                </tr>
                <tr v-if="batch.expanded" class="detail-header">
                  <td></td><td>SKU</td><td>商品名称</td><td>分类</td><td>数量</td><td>单价</td><td>总额</td><td>供应商</td>
                </tr>
              </template>
            </tbody>
          </table>
          <div v-if="!batchList.length" class="history-empty">
            <p>暂无采购记录</p>
            <small>审核通过后，采购记录将自动归档到此处，状态为「审批通过」</small>
          </div>
        </div>
        <div class="table-footer">共 {{ batchList.length }} 个采购批次，{{ procurementRecords.length }} 条商品记录</div>
      </div>

      <!-- 财务台账 Tab -->
      <div v-if="activeTab === 'finance'" class="tab-content">
        <div class="filter-bar">
          <button class="finance-sub-btn" :class="{active: financeSubTab==='inbox'}" @click="switchFinanceSubTab('inbox')">📥 收件箱</button>
          <button class="finance-sub-btn" :class="{active: financeSubTab==='payments'}" @click="switchFinanceSubTab('payments')">💰 拨款记录</button>
          <button class="finance-sub-btn" :class="{active: financeSubTab==='ledger'}" @click="switchFinanceSubTab('ledger')">📒 记账凭证</button>
          <button class="btn-xs-refresh" @click="switchFinanceSubTab(financeSubTab)">🔄 刷新</button>
        </div>
        <div v-if="financeLoading" class="history-loading">加载中...</div>

        <!-- 收件箱列表 -->
        <div v-else-if="financeSubTab==='inbox'" class="table-scroll">
          <table class="data-table">
            <thead><tr><th>审核单号</th><th>审批人</th><th>总数量</th><th>总金额</th><th>SKU数</th><th>状态</th><th>拨款单号</th><th>凭证号</th><th>接收时间</th></tr></thead>
            <tbody>
              <tr v-for="r in financeInbox" :key="r.id">
                <td><code style="color:#2563eb">{{ r.review_id }}</code></td>
                <td>{{ r.approver }}</td>
                <td>{{ r.total_qty?.toLocaleString() }} 件</td>
                <td><strong style="color:#14786c">¥{{ r.total_cost?.toLocaleString() }}</strong></td>
                <td>{{ r.item_count }}</td>
                <td><span class="badge-o" :style="{color: inboxStatusColor[r.status], borderColor: inboxStatusColor[r.status]}">{{ r.display_status }}</span></td>
                <td><code v-if="r.payment_id" style="font-size:10px">{{ r.payment_id }}</code><span v-else class="text-gray">—</span></td>
                <td><code v-if="r.voucher_no" style="font-size:10px">{{ r.voucher_no }}</code><span v-else class="text-gray">—</span></td>
                <td class="text-gray">{{ r.received_at?.replace('T',' ').substring(0,16) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!financeInbox.length" class="history-empty"><p>暂无财务收件</p><small>采购审批通过后，数据将自动推送至财务系统</small></div>
        </div>

        <!-- 拨款记录 -->
        <div v-else-if="financeSubTab==='payments'" class="table-scroll">
          <table class="data-table">
            <thead><tr><th>拨款单号</th><th>审核单号</th><th>拨款金额</th><th>拨款方式</th><th>状态</th><th>备注</th><th>拨款时间</th></tr></thead>
            <tbody>
              <tr v-for="r in financePayments" :key="r.id">
                <td><code style="color:#16a34a">{{ r.payment_id }}</code></td>
                <td><code>{{ r.review_id }}</code></td>
                <td><strong style="color:#14786c">¥{{ r.amount?.toLocaleString() }}</strong></td>
                <td><span class="tag">{{ r.payment_method === 'bank_transfer' ? '银行转账' : r.payment_method }}</span></td>
                <td><span class="badge-o" :style="{color: r.status==='paid' ? '#16a34a' : '#d9a86c', borderColor: r.status==='paid' ? '#16a34a' : '#d9a86c'}">{{ r.status==='paid' ? '已拨款' : r.status }}</span></td>
                <td class="text-gray">{{ r.note || '—' }}</td>
                <td class="text-gray">{{ r.paid_at?.replace('T',' ').substring(0,16) || '—' }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!financePayments.length" class="history-empty"><p>暂无拨款记录</p><small>财务主管审批通过后自动执行拨款</small></div>
        </div>

        <!-- 记账凭证 -->
        <div v-else-if="financeSubTab==='ledger'" class="table-scroll">
          <table class="data-table">
            <thead><tr><th>凭证号</th><th>审核单号</th><th>科目</th><th>方向</th><th>金额</th><th>业务类型</th><th>创建时间</th></tr></thead>
            <tbody>
              <tr v-for="r in financeLedger" :key="r.id" :class="{'ledger-debit': r.direction==='debit', 'ledger-credit': r.direction==='credit'}">
                <td><code>{{ r.voucher_no }}</code></td>
                <td><code>{{ r.review_id }}</code></td>
                <td><strong>{{ r.account }}</strong></td>
                <td><span class="badge-o" :style="{color: r.direction==='debit' ? '#c45757' : '#14786c', borderColor: r.direction==='debit' ? '#c45757' : '#14786c'}">{{ r.direction==='debit' ? '借方' : '贷方' }}</span></td>
                <td><strong>¥{{ r.amount?.toLocaleString() }}</strong></td>
                <td><span class="tag">{{ r.entry_type === 'procurement' ? '采购支出' : r.entry_type }}</span></td>
                <td class="text-gray">{{ r.created_at?.replace('T',' ').substring(0,16) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!financeLedger.length" class="history-empty"><p>暂无记账凭证</p><small>拨款完成后自动生成借贷双录凭证</small></div>
        </div>

        <div class="table-footer">
          <span v-if="financeSubTab==='inbox'">共 {{ financeInbox.length }} 条收件箱记录</span>
          <span v-else-if="financeSubTab==='payments'">共 {{ financePayments.length }} 条拨款记录</span>
          <span v-else>共 {{ financeLedger.length }} 条记账凭证</span>
        </div>
      </div>

      <!-- 执行历史 Tab -->
      <div v-if="activeTab === 'history'" class="tab-content">
        <div class="filter-bar">
          <button class="btn-xs-refresh" @click="loadExecutions">🔄 刷新历史</button>
        </div>
        <div v-if="historyLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll">
          <table class="data-table">
            <thead><tr><th>ID</th><th>触发方式</th><th>开始时间</th><th>状态</th><th>结束时间</th></tr></thead>
            <tbody>
              <tr v-for="r in runHistory" :key="r.id">
                <td><code>{{ r.id }}</code></td>
                <td>{{ r.trigger }}</td>
                <td>{{ r.time }}</td>
                <td><span class="badge" :class="r.status === 'success' ? 'bg-green' : r.status === 'running' ? 'bg-blue' : 'bg-red'">{{ r.status === 'success' ? '成功' : r.status === 'running' ? '运行中' : '失败' }}</span></td>
                <td class="text-gray">{{ r.stoppedAt || '—' }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!runHistory.length" class="history-empty"><p>暂无执行记录</p><small>工作流执行后，历史记录将自动显示在此处</small></div>
        </div>
        <div class="table-footer">共 {{ runHistory.length }} 条执行记录</div>
      </div>
    </section>

    <!-- ══════ 触发工作流筛选弹窗 ══════ -->
        <Teleport to="body">
          <div v-if="showTriggerModal" class="modal-overlay" @click.self="showTriggerModal = false">
            <div class="trigger-modal">
              <div class="trigger-modal-header">
                <h3>🚀 触发采购补货工作流</h3>
                <button class="modal-close-btn" @click="showTriggerModal = false">&times;</button>
              </div>
              <div class="trigger-modal-body">
                <!-- 飞书多维表格任务区 -->
                <div class="trigger-section bitable-section">
                  <label class="trigger-label">
                    📝 飞书采购任务 <small>（来自飞书多维表格，仅展示今日待处理任务）</small>
                    <button class="btn-xs-link" @click="loadBitableTasks(true)" style="float:right;font-size:12px">📂 查看全部历史</button>
                    <button class="btn-xs-link" @click="loadBitableTasks(false)" style="float:right;font-size:12px;margin-right:8px">📅 仅今天</button>
                  </label>
                  <div v-if="bitableLoading" class="bitable-loading">加载飞书任务中...</div>
                  <div v-else-if="bitableTasks.length" class="bitable-task-list">
                    <div v-for="task in bitableTasks" :key="task.id"
                      class="bitable-task-item" :class="{selected: selectedBitableTaskId === task.id}"
                      @click="selectBitableTask(task)">
                      <div class="bitable-task-check">
                        <span class="check-box" :class="{checked: selectedBitableTaskId === task.id}">{{ selectedBitableTaskId === task.id ? '✓' : '' }}</span>
                      </div>
                      <div class="bitable-task-info">
                        <div class="bitable-task-content">{{ task.task_content }}</div>
                        <div class="bitable-task-meta">
                          <span class="bitable-tag" :class="'priority-' + task.priority">{{ task.priority === 'urgent' ? '🔴 紧急' : task.priority === 'normal' ? '🟡 普通' : '⚪ 低' }}</span>
                          <span class="bitable-type">{{ task.task_type === 'inventory_adjust' ? '库存调整' : task.task_type === 'restock_request' ? '补货请求' : '库存盘点' }}</span>
                          <span class="bitable-time">{{ task.received_at?.substring(5,16).replace('T',' ') }}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div v-else class="bitable-empty">暂无飞书任务，可直接手动筛选</div>
                  <div class="trigger-text-filter">
                    <label class="trigger-label" style="font-size:12px">📝 文本筛选条件 <small>（合并飞书任务 + 手动输入，AI可读）</small></label>
                    <textarea v-model="textFilterInput" class="text-filter-input" rows="2"
                      placeholder="例如：减少积雪草舒缓爽肤水库存200件，增加维C亮白面膜采购"></textarea>
                  </div>
                </div>
                <div class="trigger-section">
                  <label class="trigger-label">📦 筛选品类 <small>（不选则分析全部品类）</small></label>
                  <div class="trigger-cats">
                    <button v-for="cat in availableCategories" :key="cat"
                      class="cat-chip" :class="{ active: selectedCategories.includes(cat) }"
                      @click="toggleCategory(cat)">
                      {{ cat }}
                    </button>
                  </div>
                  <div class="trigger-cat-actions">
                    <button class="btn-xs-link" @click="selectAllCategories">全选</button>
                    <span style="color:#ccc">|</span>
                    <button class="btn-xs-link" @click="clearAllCategories">清空（全品类）</button>
                    <span class="cat-count" v-if="selectedCategories.length">已选 {{ selectedCategories.length }} 个品类</span>
                  </div>
                </div>
                <div class="trigger-section">
                  <label class="trigger-label">🛍️ 选择需补货商品 <small>（默认只显示库存不足的商品）</small></label>
                  <div class="trigger-product-search">
                    <input type="text" v-model="productSearch" class="trigger-search-input" placeholder="🔍 搜索商品名称或SKU..." />
                    <button class="btn-xs-link" @click="selectRestockOnly">只勾选需补货</button>
                    <button class="btn-xs-link" @click="selectedSkus = []">清空勾选</button>
                    <span class="cat-count" v-if="selectedSkus.length">已选 {{ selectedSkus.length }} 个商品</span>
                  </div>
                  <div class="trigger-product-list">
                    <div v-for="p in filteredProducts" :key="p.sku" class="trigger-product-item" :class="{ selected: selectedSkus.includes(p.sku) }" @click="toggleProduct(p.sku)">
                      <div class="trigger-product-check">
                        <span class="check-box" :class="{ checked: selectedSkus.includes(p.sku) }">{{ selectedSkus.includes(p.sku) ? '✓' : '' }}</span>
                      </div>
                      <div class="trigger-product-info">
                        <div class="trigger-product-name">{{ p.name }}</div>
                        <div class="trigger-product-meta">{{ p.category }} · SKU: {{ p.sku }}</div>
                      </div>
                      <div class="trigger-product-stock">
                        <span class="stock-low" :class="{ 'stock-ok': !p.need_restock }">库存 {{ p.current_stock }}</span>
                        <span class="stock-safety">/ 安全 {{ p.safety_stock }}</span>
                      </div>
                    </div>
                    <div v-if="!filteredProducts.length" class="trigger-product-empty">当前筛选下没有需要补货的商品</div>
                  </div>
                </div>
                <div class="trigger-section">
                  <label class="trigger-label">📅 安全库存天数</label>
                  <div class="trigger-days">
                    <input type="number" v-model.number="safetyDays" min="1" max="30" class="trigger-days-input" />
                    <span class="trigger-days-hint">天（当前库存 < 日均销量 × 该天数 则需要补货）</span>
                  </div>
                </div>
                <div class="trigger-summary">
                  <span>✅ 筛选条件：</span>
                  <strong>{{ selectedCategories.length ? selectedCategories.join('、') : '全部品类' }}</strong>
                  <span style="margin-left:12px" v-if="selectedSkus.length">· {{ selectedSkus.length }}个商品</span>
                  <span style="margin-left:12px">安全库存 {{ safetyDays }} 天</span>
                </div>
              </div>
              <div class="trigger-modal-footer">
                <button class="btn-s btn-outline" @click="showTriggerModal = false">取消</button>
                <button class="btn-s btn-green" @click="triggerWorkflow" :disabled="triggering">
                  {{ triggering ? '⏳ 触发中...' : '🚀 确认触发' }}
                </button>
              </div>
            </div>
          </div>
        </Teleport>
    
        <!-- ══════ 审核详情弹窗 ══════ -->
    <Teleport to="body">
      <div v-if="showReviewDialog" class="modal-overlay" @click.self="closeReviewDialog">
        <div class="modal-box">
          <div class="modal-header">
            <h3>审核详情 — {{ reviewDetail?.review_id }}</h3>
            <button class="modal-close" @click="closeReviewDialog">&times;</button>
          </div>
          <div v-if="reviewDetailLoading" class="modal-body">加载中...</div>
          <div v-else-if="reviewDetail" class="modal-body">
            <div class="review-summary">
              <span class="badge-o" :style="{ color: reviewStatusColorMap[reviewDetail.status], borderColor: reviewStatusColorMap[reviewDetail.status] }">{{ reviewStatusLabelMap[reviewDetail.status] }}</span>
              <span>审核人：<select v-model="reviewApprover" class="input-sm"><option v-for="a in reviewApproverOptions" :key="a" :value="a">{{ a }}</option></select></span>
              <span>触发：{{ reviewDetail.trigger_type === 'manual' ? '手动' : '定时' }}</span>
              <span>创建：{{ reviewDetail.created_at?.replace('T',' ') }}</span>
              <button class="btn-s btn-outline btn-download" @click="downloadReviewExcel">📥 下载 Excel 报表</button>
            </div>

            <!-- ═══ AI 结构化采购建议 ═══ -->
            <div v-if="aiRecommendation" class="ai-report">
              <div class="ai-report-header">
                <span class="ai-icon">🤖</span>
                <h4>AI 智能采购建议</h4>
                <span class="ai-strategy-tag">{{ aiRecommendation.strategy }}</span>
              </div>

              <!-- 核心指标卡片 -->
              <div class="ai-metrics">
                <div class="ai-metric-card">
                  <div class="ai-metric-value">{{ aiRecommendation.totalQty.toLocaleString() }}</div>
                  <div class="ai-metric-label">总采购量（件）</div>
                </div>
                <div class="ai-metric-card">
                  <div class="ai-metric-value">{{ aiRecommendation.skuCount }}</div>
                  <div class="ai-metric-label">涉及 SKU</div>
                </div>
                <div class="ai-metric-card">
                  <div class="ai-metric-value">{{ aiRecommendation.categories.length }}</div>
                  <div class="ai-metric-label">覆盖品类</div>
                </div>
                <div class="ai-metric-card" :class="{ 'ai-metric-warn': aiRecommendation.urgentItems.length > 0 }">
                  <div class="ai-metric-value">{{ aiRecommendation.urgentItems.length }}</div>
                  <div class="ai-metric-label">紧急补货</div>
                </div>
                <div class="ai-metric-card" :class="{ 'ai-metric-safe': aiRecommendation.riskItems.length > 0 }">
                  <div class="ai-metric-value">{{ aiRecommendation.riskItems.length }}</div>
                  <div class="ai-metric-label">库存冗余</div>
                </div>
              </div>

              <!-- 紧急补货预警 -->
              <div v-if="aiRecommendation.urgentItems.length > 0" class="ai-section ai-section-urgent">
                <div class="ai-section-title">🚨 紧急补货（可售不足 3 天）</div>
                <div class="ai-urgent-list">
                  <span v-for="u in aiRecommendation.urgentItems" :key="u.sku" class="ai-urgent-chip">
                    <strong>{{ u.sku_name }}</strong> 库存 {{ u.current_stock }}件，可售 {{ u.days }}天，建议补 {{ u.editable_qty || u.ai_suggested_qty }}件
                  </span>
                </div>
              </div>

              <!-- 品类优先级分析 -->
              <div class="ai-section">
                <div class="ai-section-title">📊 品类采购优先级</div>
                <table class="ai-cat-table">
                  <thead><tr><th>优先级</th><th>品类</th><th>SKU 数</th><th>采购量</th><th>占比</th><th>平均可售</th><th>建议</th></tr></thead>
                  <tbody>
                    <tr v-for="(cat, idx) in aiRecommendation.categories" :key="cat.name">
                      <td><span class="ai-priority" :class="'p' + (idx+1)">P{{ idx+1 }}</span></td>
                      <td><strong>{{ cat.name }}</strong></td>
                      <td>{{ cat.count }}</td>
                      <td><strong>{{ cat.qty.toLocaleString() }} 件</strong></td>
                      <td>
                        <div class="ai-pct-bar">
                          <div class="ai-pct-fill" :style="{ width: cat.pct + '%' }"></div>
                          <span>{{ cat.pct }}%</span>
                        </div>
                      </td>
                      <td :class="{ 'text-red': cat.avgDays < 3 }">{{ cat.avgDays }} 天</td>
                      <td class="ai-cat-advice">{{ cat.avgDays < 3 ? '立即补货' : cat.avgDays < 10 ? '正常补货' : '酌情补货' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <!-- 库存冗余预警 -->
              <div v-if="aiRecommendation.riskItems.length > 0" class="ai-section ai-section-risk">
                <div class="ai-section-title">⚠️ 库存冗余提示（可售超 20 天）</div>
                <div class="ai-risk-list">
                  <span v-for="r in aiRecommendation.riskItems" :key="r.sku" class="ai-risk-chip">
                    <strong>{{ r.sku_name }}</strong> 可售 {{ r.days }} 天，库存偏高，建议观察动销后再追加
                  </span>
                </div>
              </div>

              <div class="ai-footer-note">
                💡 以上建议基于当前库存、日均销量及采购规则综合计算，请结合实际动销情况确认后审批。
              </div>
            </div>

            <!-- ═══ 明细数据表 ═══ -->
            <div class="detail-table-header">
              <h4>📝 采购明细数据</h4>
            </div>
            <table class="data-table review-detail-table">
              <thead><tr><th>SKU</th><th>商品</th><th>分类</th><th>当前库存</th><th>安全库存</th><th>日均销量</th><th>可售天数</th><th>AI建议量</th><th>最终采购量</th><th>建议理由</th></tr></thead>
              <tbody>
                <tr v-for="item in reviewDetail.items" :key="item.sku">
                  <td><code>{{ item.sku }}</code></td>
                  <td class="cell-name">{{ item.sku_name }}</td>
                  <td><span class="tag">{{ item.category }}</span></td>
                  <td>{{ item.current_stock }}</td>
                  <td>{{ item.safety_stock }}</td>
                  <td>{{ item.daily_sales_avg }}</td>
                  <td>{{ item.current_stock && item.daily_sales_avg ? Math.round(item.current_stock / item.daily_sales_avg) : '—' }}</td>
                  <td><strong>{{ item.ai_suggested_qty }}</strong></td>
                  <td>
                    <input v-if="reviewDetail.status === 'pending'" type="number" class="input-qty" v-model.number="item.editable_qty" min="0" />
                    <span v-else>{{ item.human_modified_qty || item.ai_suggested_qty }}</span>
                  </td>
                  <td class="cell-reason">{{ item.reason }}</td>
                </tr>
              </tbody>
            </table>
            <div class="review-total">
              <strong>总采购量：{{ reviewDetail.items?.reduce((s,i) => s + (i.editable_qty || i.ai_suggested_qty), 0).toLocaleString() }} 件</strong>
            </div>
            <div v-if="reviewDetail.status === 'pending'" class="review-actions">
              <input v-model="reviewComment" class="input" placeholder="审批意见（可选）" />
              <button class="btn-s btn-blue" :disabled="approving || rejecting" @click="approveReview">
                {{ approving ? '⏳ 处理中...' : '✅ 审批通过' }}
              </button>
              <button class="btn-s btn-red" :disabled="approving || rejecting" @click="rejectReview">
                {{ rejecting ? '⏳ 处理中...' : '❌ 驳回' }}
              </button>
            </div>
            <!-- 驳回原因输入区 + 修改建议 -->
            <div v-if="showRejectReason" class="reject-reason-box">
              <label>📝 驳回原因（工作流将携带此原因 + 修改建议重新执行）：</label>
              <textarea v-model="rejectReason" class="reject-textarea" rows="2" placeholder="例如：当前资金紧张，缓采购；或部分 SKU 建议量偏高..."></textarea>
                          
              <div class="reject-mod-hint">💡 如需调整采购量，直接在上方明细表的「最终采购量」列修改数值，驳回时会自动携带修改建议重新触发 AI 计算</div>
                          
              <div v-if="reviewDetail?.items?.some(i => i.editable_qty !== i.ai_suggested_qty)" class="reject-mod-preview">
                <strong>已修改的 SKU：</strong>
                <span v-for="item in reviewDetail.items.filter(i => i.editable_qty !== i.ai_suggested_qty)" :key="item.sku" class="reject-mod-chip">
                  {{ item.sku_name }}：{{ item.ai_suggested_qty }} → <strong>{{ item.editable_qty }}</strong> 件
                </span>
              </div>
                          
              <div class="reject-btns">
                <button class="btn-s btn-red" :disabled="rejecting" @click="rejectReview">
                  {{ rejecting ? '⏳ 处理中...' : '🔄 驳回并重新触发' }}
                </button>
                <button class="btn-s btn-outline" :disabled="rejecting" @click="showRejectReason = false; rejectReason = ''">取消</button>
              </div>
            </div>
            <div v-if="reviewDetail.status !== 'pending'" class="review-actions">
              <p class="text-gray">审批结果：{{ reviewDetail.status === 'approved' ? '已通过' : '已拒绝' }}，审批人：{{ reviewDetail.approver }}，意见：{{ reviewDetail.comment || '无' }}</p>
            </div>
          </div>
          <div v-else class="modal-body">加载失败，请重试</div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.biz-page { display: flex; flex-direction: column; background: #f5f5f7; }

/* ═══ 顶部：工作流 ═══ */
.biz-top { display: flex; flex-direction: column; background: #fafbfc; border-bottom: 2px solid #e8e8ec; padding: 14px 20px; gap: 10px; }
.top-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px; }
.top-title { display: flex; align-items: center; gap: 8px; }
.top-title h3 { margin: 0; font-size: 16px; color: #1e293b; }
.top-actions { display: flex; gap: 6px; flex-wrap: wrap; }

/* ═══ 底部：库存模块 ═══ */
.biz-bottom { display: flex; flex-direction: column; background: #fff; }
.bottom-header { padding: 14px 20px 0; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.bottom-header h3 { margin: 0; font-size: 16px; color: #1e293b; }
.left-subtitle { font-size: 12px; color: #94a3b8; }

/* 自动弹窗提示 */
.auto-pop-notice { font-size: 12px; color: #2563eb; background: rgba(37,99,235,0.08); padding: 4px 12px; border-radius: 6px; font-weight: 500; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.5s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

.tabs { display: flex; gap: 4px; padding: 10px 20px; border-bottom: 1px solid #f1f5f9; }
.tab-btn { padding: 7px 16px; border-radius: 8px; border: none; background: transparent; font-size: 13px; color: #64748b; cursor: pointer; transition: all 150ms; }
.tab-btn:hover { background: #f1f5f9; }
.tab-btn.active { background: #2563eb; color: #fff; font-weight: 600; }
.tab-content { display: flex; flex-direction: column; padding: 0 20px 12px; }

.filter-bar { display: flex; gap: 8px; padding: 10px 0; align-items: center; }
.input { padding: 7px 12px; border-radius: 8px; border: 1px solid #e2e8f0; background: #fff; font-size: 12px; color: #334155; flex: 1; min-width: 0; }
.input:focus { outline: none; border-color: #2563eb; }
.table-scroll { flex: 1; overflow: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.data-table th { padding: 8px 10px; background: #f8fafc; color: #64748b; font-weight: 600; text-align: left; border-bottom: 1px solid #e2e8f0; white-space: nowrap; position: sticky; top: 0; z-index: 1; }
.data-table td { padding: 7px 10px; border-bottom: 1px solid #f1f5f9; color: #334155; }
.data-table tr:hover { background: #f8fafc; }
.cell-name { max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-warn { background: rgba(217,168,108,0.06); }
.text-red { color: #c45757; font-weight: 600; }
.text-gray { color: #ccc; }
.tag { display: inline-block; padding: 1px 7px; border-radius: 5px; background: rgba(20,120,108,0.08); color: #14786c; font-size: 11px; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 8px; color: #fff; font-size: 11px; font-weight: 600; }
.badge-o { display: inline-block; padding: 2px 8px; border-radius: 8px; border: 1px solid; font-size: 11px; font-weight: 600; }
.bg-green { background: #14786c; } .bg-blue { background: #2563eb; } .bg-red { background: #c45757; }
.table-footer { padding: 6px 0; font-size: 11px; color: #999; }

/* 审核列表提示 */
.review-hint { font-size: 11px; color: #94a3b8; white-space: nowrap; }

/* 按钮 */
.btn-s { display: flex; align-items: center; gap: 4px; padding: 6px 12px; border-radius: 7px; font-size: 12px; font-weight: 500; cursor: pointer; border: none; transition: all 150ms; }
.btn-outline { border: 1px solid #e2e8f0; background: #fff; color: #64748b; }
.btn-outline:hover { background: #f1f5f9; }
.btn-blue { background: #2563eb; color: #fff; box-shadow: 0 2px 6px rgba(37,99,235,0.2); }
.btn-blue:hover { background: #1d4ed8; }
.btn-blue:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-green { background: #16a34a; color: #fff; box-shadow: 0 2px 6px rgba(22,163,74,0.25); }
.btn-green:hover { background: #15803d; }
.btn-green:disabled { opacity: 0.5; cursor: not-allowed; }
.trigger-result { padding: 8px 14px; border-radius: 8px; font-size: 12px; font-weight: 500; }
.trigger-result.success { background: rgba(22,163,74,0.08); color: #16a34a; border: 1px solid rgba(22,163,74,0.2); }
.trigger-result.error { background: rgba(196,87,87,0.08); color: #c45757; border: 1px solid rgba(196,87,87,0.2); }
.btn-red { background: #c45757; color: #fff; box-shadow: 0 2px 6px rgba(196,87,87,0.2); }
.btn-red:hover { background: #a84444; }
.btn-download { border: 1px solid #2563eb; color: #2563eb; background: rgba(37,99,235,0.04); }
.btn-download:hover { background: rgba(37,99,235,0.1); }

/* n8n */
.n8n-badge { padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; background: rgba(196,87,87,0.1); color: #c45757; }
.n8n-badge.online { background: rgba(20,120,108,0.1); color: #14786c; }
.n8n-offline-banner { display: flex; align-items: center; gap: 12px; padding: 14px; border-radius: 10px; background: rgba(217,168,108,0.08); border: 1px solid rgba(217,168,108,0.2); }
.offline-icon { font-size: 20px; }
.offline-text { flex: 1; }
.offline-text strong { font-size: 13px; color: #1e293b; }
.offline-text p { margin: 2px 0; font-size: 12px; color: #64748b; }
.offline-text code { padding: 1px 6px; border-radius: 4px; background: rgba(0,0,0,0.06); font-size: 11px; }
.n8n-iframe-wrap { height: 620px; border-radius: 10px; overflow: hidden; border: 1px solid #e8e8ec; background: #fff; }
.n8n-iframe { width: 100%; height: 100%; border: none; }

/* 执行历史 */
.history-loading { padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; }
.history-empty { padding: 24px; text-align: center; }
.history-empty p { margin: 0; font-size: 13px; color: #94a3b8; }
.history-empty small { font-size: 11px; color: #cbd5e1; }

/* 审核详情按钮 */
.btn-xs-detail { padding: 3px 10px; border-radius: 5px; border: 1px solid #2563eb; background: rgba(37,99,235,0.06); font-size: 11px; color: #2563eb; cursor: pointer; font-weight: 600; }
.btn-xs-detail:hover { background: #2563eb; color: #fff; }
.btn-xs-refresh { padding: 3px 10px; border-radius: 5px; border: 1px solid #e2e8f0; background: #fff; font-size: 11px; color: #64748b; cursor: pointer; }
.btn-xs-refresh:hover { background: #f1f5f9; }
.btn-xs-detail { padding: 4px 12px; border-radius: 6px; border: 1px solid #3b82f6; background: rgba(59,130,246,0.08); font-size: 11px; color: #3b82f6; cursor: pointer; font-weight: 600; white-space: nowrap; }
.btn-xs-detail:hover { background: rgba(59,130,246,0.15); }
.batch-row:hover { background: rgba(59,130,246,0.04); }
.detail-row { background: #f8fafc; font-size: 12px; }
.detail-row td { padding: 6px 10px !important; border-top: none !important; }
.detail-header { background: #eef2ff; font-size: 11px; font-weight: 600; color: #64748b; }
.detail-header td { padding: 4px 10px !important; border-top: 1px solid #e2e8f0 !important; }

/* 模态弹窗 */
.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 9999; display: flex; align-items: center; justify-content: center; }

/* 触发筛选弹窗 */
.trigger-modal { background: #fff; border-radius: 16px; width: 680px; max-width: 95vw; box-shadow: 0 24px 80px rgba(0,0,0,0.3); overflow: hidden; }
.trigger-modal-header { display: flex; align-items: center; justify-content: space-between; padding: 20px 24px 16px; border-bottom: 1px solid #f0f0f0; }
.trigger-modal-header h3 { margin: 0; font-size: 18px; }
.modal-close-btn { width: 32px; height: 32px; border-radius: 8px; border: none; background: #f5f5f5; font-size: 20px; cursor: pointer; display: flex; align-items: center; justify-content: center; }
.modal-close-btn:hover { background: #eee; }
.trigger-modal-body { padding: 20px 24px; }
.trigger-section { margin-bottom: 20px; }
.trigger-label { display: block; font-size: 14px; font-weight: 600; margin-bottom: 10px; color: #333; }
.trigger-label small { font-weight: 400; color: #999; }
.trigger-cats { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.cat-chip { padding: 8px 16px; border-radius: 20px; border: 1.5px solid #e0e0e0; background: #fff; font-size: 13px; cursor: pointer; transition: all 0.15s; color: #555; }
.cat-chip:hover { border-color: #14786c; color: #14786c; }
.cat-chip.active { background: #14786c; color: #fff; border-color: #14786c; }
.trigger-cat-actions { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.btn-xs-link { border: none; background: none; color: #3b82f6; cursor: pointer; font-size: 12px; padding: 0; }
.btn-xs-link:hover { text-decoration: underline; }
.cat-count { color: #14786c; font-weight: 600; margin-left: 8px; }
.trigger-days { display: flex; align-items: center; gap: 10px; }
.trigger-days-input { width: 60px; padding: 8px 10px; border: 1.5px solid #e0e0e0; border-radius: 8px; font-size: 14px; text-align: center; }
.trigger-days-input:focus { border-color: #14786c; outline: none; }
.trigger-days-hint { font-size: 12px; color: #999; }
.trigger-summary { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 10px; padding: 12px 16px; font-size: 13px; color: #333; }
.trigger-modal-footer { display: flex; justify-content: flex-end; gap: 10px; padding: 16px 24px; border-top: 1px solid #f0f0f0; }
/* 商品筛选列表 */
.trigger-product-search { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.trigger-search-input { flex: 1; min-width: 160px; padding: 8px 12px; border: 1.5px solid #e0e0e0; border-radius: 8px; font-size: 13px; }
.trigger-search-input:focus { border-color: #14786c; outline: none; }
.trigger-product-list { max-height: 200px; overflow-y: auto; border: 1px solid #f0f0f0; border-radius: 10px; }
.trigger-product-item { display: flex; align-items: center; gap: 12px; padding: 10px 14px; cursor: pointer; border-bottom: 1px solid #f8f8f8; transition: background 0.1s; }
.trigger-product-item:last-child { border-bottom: none; }
.trigger-product-item:hover { background: #f8fffe; }
.trigger-product-item.selected { background: #f0fdf4; }
.trigger-product-check { flex-shrink: 0; }
.check-box { display: inline-flex; align-items: center; justify-content: center; width: 18px; height: 18px; border: 1.5px solid #ccc; border-radius: 4px; font-size: 12px; color: #fff; transition: all 0.1s; }
.check-box.checked { background: #14786c; border-color: #14786c; }
.trigger-product-info { flex: 1; min-width: 0; }
.trigger-product-name { font-size: 13px; font-weight: 600; color: #1e293b; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.trigger-product-meta { font-size: 11px; color: #94a3b8; margin-top: 2px; }
.trigger-product-stock { flex-shrink: 0; text-align: right; font-size: 12px; }
.stock-low { color: #c45757; font-weight: 600; }
.stock-low.stock-ok { color: #14786c; }
.stock-safety { color: #94a3b8; font-size: 11px; }
.trigger-product-empty { padding: 20px; text-align: center; color: #94a3b8; font-size: 13px; }
.modal-box { background: #fff; border-radius: 12px; width: 90vw; max-width: 1100px; max-height: 85vh; display: flex; flex-direction: column; box-shadow: 0 8px 32px rgba(0,0,0,0.2); }
.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; border-bottom: 1px solid #e8e8ec; }
.modal-header h3 { margin: 0; font-size: 15px; color: #1e293b; }
.modal-close { border: none; background: transparent; font-size: 22px; color: #94a3b8; cursor: pointer; padding: 0 6px; }
.modal-close:hover { color: #c45757; }
.modal-body { flex: 1; overflow-y: auto; padding: 16px 20px; }

.review-summary { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; font-size: 12px; color: #64748b; }
.input-sm { padding: 3px 8px; border-radius: 5px; border: 1px solid #e2e8f0; font-size: 12px; }
.review-detail-table { font-size: 11px; }
.review-detail-table th { font-size: 11px; }
.cell-reason { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11px; color: #64748b; }
.input-qty { width: 70px; padding: 3px 6px; border-radius: 5px; border: 1px solid #2563eb; font-size: 12px; text-align: center; }
.review-total { padding: 10px 0; font-size: 14px; color: #1e293b; border-top: 1px solid #e8e8ec; margin-top: 8px; }
.review-actions { display: flex; gap: 10px; align-items: center; padding-top: 10px; }
.review-actions .input { flex: 1; }

/* 驳回原因 */
.reject-reason-box { margin-top: 12px; padding: 14px; background: rgba(196,87,87,0.04); border: 1px solid rgba(196,87,87,0.15); border-radius: 8px; }
.reject-reason-box label { display: block; font-size: 12px; color: #c45757; font-weight: 600; margin-bottom: 8px; }

/* ═══ AI 结构化采购建议 ═══ */
.ai-report { margin: 12px 0; border: 1px solid #e0e7ff; border-radius: 12px; background: linear-gradient(135deg, #f8faff 0%, #f0f5ff 100%); overflow: hidden; }
.ai-report-header { display: flex; align-items: center; gap: 8px; padding: 14px 16px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #fff; }
.ai-report-header h4 { margin: 0; font-size: 15px; font-weight: 700; flex: 1; }
.ai-icon { font-size: 20px; }
.ai-strategy-tag { padding: 4px 12px; border-radius: 20px; background: rgba(255,255,255,0.2); font-size: 12px; font-weight: 600; white-space: nowrap; }

.ai-metrics { display: flex; gap: 8px; padding: 12px 16px; flex-wrap: wrap; }
.ai-metric-card { flex: 1; min-width: 90px; text-align: center; padding: 10px 6px; border-radius: 10px; background: #fff; border: 1px solid #e8ecf5; }
.ai-metric-value { font-size: 22px; font-weight: 800; color: #1e293b; line-height: 1.2; }
.ai-metric-label { font-size: 11px; color: #94a3b8; margin-top: 2px; }
.ai-metric-warn .ai-metric-value { color: #c45757; }
.ai-metric-warn { border-color: rgba(196,87,87,0.3); background: rgba(196,87,87,0.03); }
.ai-metric-safe .ai-metric-value { color: #d9a86c; }
.ai-metric-safe { border-color: rgba(217,168,108,0.3); background: rgba(217,168,108,0.03); }

.ai-section { padding: 0 16px 12px; }
.ai-section-title { font-size: 13px; font-weight: 700; color: #1e293b; margin-bottom: 8px; padding-top: 8px; }
.ai-section-urgent { background: rgba(196,87,87,0.03); margin: 0 10px; border-radius: 8px; padding: 8px 12px; }
.ai-section-risk { background: rgba(217,168,108,0.05); margin: 0 10px; border-radius: 8px; padding: 8px 12px; }

.ai-urgent-list, .ai-risk-list { display: flex; flex-direction: column; gap: 4px; }
.ai-urgent-chip { display: block; padding: 6px 10px; border-radius: 6px; background: rgba(196,87,87,0.06); border-left: 3px solid #c45757; font-size: 12px; color: #334155; }
.ai-urgent-chip strong { color: #c45757; }
.ai-risk-chip { display: block; padding: 6px 10px; border-radius: 6px; background: rgba(217,168,108,0.08); border-left: 3px solid #d9a86c; font-size: 12px; color: #334155; }
.ai-risk-chip strong { color: #b8860b; }

.ai-cat-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.ai-cat-table th { padding: 7px 8px; background: #eef2ff; color: #475569; font-weight: 600; text-align: left; border-bottom: 1px solid #d4daf0; font-size: 11px; }
.ai-cat-table td { padding: 7px 8px; border-bottom: 1px solid #f1f5f9; }
.ai-cat-table tr:hover { background: rgba(37,99,235,0.03); }
.ai-priority { display: inline-block; width: 28px; height: 20px; line-height: 20px; text-align: center; border-radius: 4px; font-size: 11px; font-weight: 700; color: #fff; }
.ai-priority.p1 { background: #c45757; }
.ai-priority.p2 { background: #d9a86c; }
.ai-priority.p3 { background: #2563eb; }
.ai-priority.p4 { background: #64748b; }
.ai-priority.p5 { background: #94a3b8; }
.ai-pct-bar { display: flex; align-items: center; gap: 6px; min-width: 80px; }
.ai-pct-fill { height: 8px; border-radius: 4px; background: linear-gradient(90deg, #2563eb, #14786c); min-width: 4px; }
.ai-pct-bar span { font-size: 11px; color: #64748b; font-weight: 600; }
.ai-cat-advice { font-size: 11px; color: #14786c; font-weight: 600; }

.ai-footer-note { padding: 10px 16px; font-size: 11px; color: #94a3b8; border-top: 1px solid #e8ecf5; background: rgba(255,255,255,0.5); }

.detail-table-header { display: flex; align-items: center; margin: 14px 0 6px; }
.detail-table-header h4 { margin: 0; font-size: 14px; color: #475569; }
.reject-textarea { width: 100%; padding: 8px 12px; border-radius: 6px; border: 1px solid #e2e8f0; font-size: 12px; resize: vertical; box-sizing: border-box; }
.reject-textarea:focus { outline: none; border-color: #c45757; }
.reject-btns { display: flex; gap: 8px; margin-top: 8px; }
.reject-mod-hint { font-size: 11px; color: #8b6914; background: #fffbe6; padding: 8px 10px; border-radius: 6px; margin-top: 8px; line-height: 1.5; }
.reject-mod-preview { margin-top: 8px; padding: 8px 10px; background: #fff0f0; border-radius: 6px; font-size: 12px; }
.reject-mod-preview strong { color: #c45757; display: block; margin-bottom: 4px; }
.reject-mod-chip { display: inline-block; background: #fff; border: 1px solid #f0d0d0; border-radius: 4px; padding: 2px 8px; margin: 2px 4px; font-size: 11px; color: #c45757; }

/* ═══ 财务台账 ═══ */
.finance-sub-btn { padding: 6px 14px; border-radius: 7px; border: 1px solid #e2e8f0; background: #fff; font-size: 12px; cursor: pointer; transition: all 150ms; }
.finance-sub-btn:hover { background: #f1f5f9; }
.finance-sub-btn.active { background: #14786c; color: #fff; border-color: #14786c; }
.ledger-debit { background: rgba(196,87,87,0.03); }
.ledger-credit { background: rgba(20,120,108,0.03); }

/* ═══ 飞书多维表格任务 ═══ */
.bitable-section { background: linear-gradient(135deg, #f0f9ff 0%, #e8f4fd 100%); border: 1px solid #bfdbfe; border-radius: 10px; padding: 14px; }
.bitable-loading { padding: 12px; text-align: center; font-size: 12px; color: #94a3b8; }
.bitable-task-list { max-height: 140px; overflow-y: auto; border: 1px solid #e0e7ff; border-radius: 8px; background: #fff; margin-bottom: 10px; }
.bitable-task-item { display: flex; align-items: center; gap: 10px; padding: 8px 12px; cursor: pointer; border-bottom: 1px solid #f8f8f8; transition: background 0.1s; }
.bitable-task-item:last-child { border-bottom: none; }
.bitable-task-item:hover { background: #f0f9ff; }
.bitable-task-item.selected { background: #eff6ff; }
.bitable-task-check { flex-shrink: 0; }
.bitable-task-info { flex: 1; min-width: 0; }
.bitable-task-content { font-size: 13px; font-weight: 500; color: #1e293b; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bitable-task-meta { display: flex; gap: 8px; margin-top: 2px; font-size: 11px; color: #94a3b8; }
.bitable-tag { padding: 1px 6px; border-radius: 4px; font-size: 10px; font-weight: 600; }
.bitable-tag.priority-urgent { background: rgba(196,87,87,0.1); color: #c45757; }
.bitable-tag.priority-normal { background: rgba(217,168,108,0.1); color: #b8860b; }
.bitable-tag.priority-low { background: rgba(148,163,184,0.1); color: #94a3b8; }
.bitable-type { color: #64748b; }
.bitable-time { color: #cbd5e1; }
.bitable-empty { padding: 10px; text-align: center; font-size: 12px; color: #94a3b8; background: #fff; border-radius: 8px; border: 1px dashed #e2e8f0; margin-bottom: 10px; }
.text-filter-input { width: 100%; padding: 8px 12px; border-radius: 8px; border: 1px solid #e2e8f0; font-size: 12px; resize: vertical; box-sizing: border-box; font-family: inherit; }
.text-filter-input:focus { outline: none; border-color: #2563eb; box-shadow: 0 0 0 2px rgba(37,99,235,0.1); }
</style>
