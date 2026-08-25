<script setup>
import { ref, computed, onMounted, onUnmounted, reactive } from "vue";
import * as XLSX from "xlsx";

// 鈹€鈹€ n8n 杩炴帴鐘舵€?鈹€鈹€
const n8nOnline = ref(false);
const n8nUrl = ref("http://localhost:5678");
const n8nWorkflowId = ref("");
const n8nLoading = ref(true);
const n8nIframeSrc = ref("");

async function checkN8nStatus() {
  n8nLoading.value = true;
  try {
    const res = await fetch("/gateway/n8n-status");
    const json = await readJsonSafely(res);
    n8nOnline.value = json.data?.online || false;
    n8nUrl.value = json.data?.n8n_url || "http://localhost:5678";
    n8nWorkflowId.value = json.data?.workflow_id || "";
    if (n8nOnline.value) {
      await loginN8n();
      n8nIframeSrc.value = n8nWorkflowId.value
        ? `/gateway/n8n-proxy/workflow/${n8nWorkflowId.value}`
        : "/gateway/n8n-proxy/workflows";
    }
  } catch (e) {
    n8nOnline.value = false;
  } finally {
    n8nLoading.value = false;
  }
}
async function loginN8n() {
  // 閫氳繃 vite 浠ｇ悊鍙戦€?n8n 鐧诲綍璇锋眰锛屼唬鐞嗚嚜鍔ㄦ崟鑾峰苟娉ㄥ叆 session cookie
  try {
    const resp = await fetch("/gateway/n8n-login", {
      method: "POST"
    });
    if (resp.ok) {
      console.log("[缃戝叧] n8n 鐧诲綍鎴愬姛锛岀綉鍏冲凡绠＄悊 session cookie");
    } else {
      console.warn("[缃戝叧] n8n 鐧诲綍澶辫触:", resp.status);
    }
  } catch (e) {
    console.warn("[n8n] 鐧诲綍澶辫触:", e);
  }
}

let n8nStatusTimer = null;

onMounted(() => {
  checkN8nStatus();
  loadInventory();
  loadReviews();
  loadProcurementRecords();
  n8nStatusTimer = setInterval(checkN8nStatus, 30000);
});

onUnmounted(() => {
  if (n8nStatusTimer) clearInterval(n8nStatusTimer);
});

function openN8nEditor() {
  const path = n8nWorkflowId.value ? `/workflow/${n8nWorkflowId.value}` : "/workflows";
  window.open(`${n8nUrl.value}${path}`, '_blank');
}

async function importWorkflow() {
  try {
    const res = await fetch("/api/v1/procurement/workflow/import", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "閲囪喘琛ヨ揣鑷姩鍖栧伐浣滄祦", nodes: [], connections: {}, settings: { executionOrder: "v1" } })
    });
    const json = await res.json();
    if (json.code === 200) alert(`宸ヤ綔娴佸鍏ユ垚鍔燂紒ID: ${json.data?.id}`);
    else alert(`瀵煎叆澶辫触: ${json.message}`);
  } catch (e) { alert(`瀵煎叆澶辫触: ${e.message}`); }
}

async function importCustomTradeWorkflow() {
  try {
    const template = encodeURIComponent("澶栬锤闈炴爣瀹氬埗椤圭洰宸ヤ綔娴?json");
    const res = await fetch(`/api/v1/procurement/workflow/import-template?template=${template}`, {
      method: "POST"
    });
    const json = await res.json();
    if (json.code === 200) alert(`澶栬锤闈炴爣宸ヤ綔娴佸鍏ユ垚鍔燂紒ID: ${json.data?.id}`);
    else alert(`瀵煎叆澶辫触: ${json.message}`);
  } catch (e) { alert(`瀵煎叆澶辫触: ${e.message}`); }
}

// 鈹€鈹€ 瑙﹀彂宸ヤ綔娴?鈹€鈹€
const triggering = ref(false);
const triggerResult = ref("");
const customTradeTriggering = ref(false);
const latestStandardTextFilter = ref("");

async function readJsonSafely(res) {
  const text = await res.text();
  if (!text.trim()) return {};
  try {
    return JSON.parse(text);
  } catch (e) {
    throw new Error(text.slice(0, 180) || e.message);
  }
}

async function triggerWorkflow() {
  if (!n8nOnline.value) {
    alert("n8n 未启动，无法触发采购补货工作流");
    return;
  }

  triggering.value = true;
  triggerResult.value = "正在触发采购补货工作流，AI 正在分析库存...";

  try {
    let text_filter = "";
    try {
      const tasksRes = await fetch("/api/v1/procurement/bitable/tasks?status=pending&limit=10&today_only=true");
      const tasksJson = await readJsonSafely(tasksRes);
      const tasks = (tasksJson.data || []).filter(t => t.task_content && t.task_content !== "{{任务内容}}");
      if (tasks.length > 0) {
        text_filter = tasks.map(t => t.task_content).join("；");
        bitableTasks.value = tasks;
      }
    } catch (e) {
      console.warn("获取飞书任务失败:", e);
    }

    const res = await fetch("/api/v1/procurement/workflow/trigger", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category_list: [], goods_type: "old", safety_stock_days: 7, text_filter })
    });
    const json = await readJsonSafely(res);
    latestStandardTextFilter.value = text_filter;

    if (!res.ok) throw new Error(json.message || json.msg || `HTTP ${res.status}`);

    if (json.code === 200) {
      const data = json.data || {};
      if (data.review_id) {
        triggerResult.value = `采购补货审核单 ${data.review_id} 已生成：共 ${data.item_count} 条建议，总量 ${data.total_qty} 件`;
        activeTab.value = "review";
        await loadReviews();
        await openReviewDetail(data.review_id);
      } else {
        triggerResult.value = json.message || "采购补货工作流已触发，请稍后刷新查看";
      }
      setTimeout(() => { loadExecutions(); loadReviews(); }, 2000);
    } else {
      triggerResult.value = "采购补货触发失败: " + (json.msg || json.message || "未知错误");
    }
  } catch (e) {
    triggerResult.value = "采购补货触发失败: " + (e.message || e);
  } finally {
    triggering.value = false;
    setTimeout(() => { triggerResult.value = ""; }, 12000);
  }
}

async function triggerCustomTradeDemo() {
  if (!n8nOnline.value) {
    alert("n8n 未启动，无法触发非标流程演示");
    return;
  }

  customTradeTriggering.value = true;
  triggerResult.value = "正在模拟阿里巴巴海外询盘，生成项目台账并发送销售确认卡片...";

  try {
    const res = await fetch("http://127.0.0.1:9002/api/v1/custom-trade/demo/run-inquiry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    });
    const json = await readJsonSafely(res);

    if (!res.ok) throw new Error(json.message || json.msg || `HTTP ${res.status}`);

    if (json.code === 200) {
      const project = json.data?.project || {};
      const salesGate = json.data?.sales_gate?.feishu || {};
      const notifyText = salesGate.code === 0 || salesGate.StatusCode === 0
        ? "销售人工确认卡片已发送，等待销售点击后再进入BOM工艺审核"
        : "项目已建档，但销售飞书卡片可能未发送成功，请检查机器人配置";
      const ownerName = project.owner?.name || "-";
      triggerResult.value = `非标询盘已接入：项目 ${project.project_id || "-"} 已建档，销售负责人 ${ownerName}，${notifyText}`;
    } else {
      triggerResult.value = "非标流程触发失败: " + (json.message || "未知错误");
    }
  } catch (e) {
    triggerResult.value = "非标流程触发失败: " + (e.message || e);
  } finally {
    customTradeTriggering.value = false;
    setTimeout(() => { triggerResult.value = ""; }, 12000);
  }
}
const standardWorkflowNodes = [
  { icon: "⏱", title: "定时/手动触发", desc: "工作日巡检库存或人工触发", tone: "blue", engine: "n8n Schedule Trigger / Webhook", endpoint: "/api/v1/procurement/workflow/trigger", input: "category_list, goods_type, safety_stock_days, text_filter", output: "workflow execution / review_id", config: "配置定时规则或手动触发参数，支持读取飞书多维表格文本任务。", sample: '{ "category_list": [], "goods_type": "old", "safety_stock_days": 7, "text_filter": "护肤品不采购" }' },
  { icon: "📦", title: "查询成品库存", desc: "读取库存、在途、安全库存", tone: "teal", engine: "HTTP Request", endpoint: "/api/v1/n8n/webhook/query-inventory", input: "category_list, goods_type, safety_stock_days", output: "sku_list", config: "用于标品采购补货流程，从 MySQL/本地库存读取库存、在途、安全库存和日均销量。", sample: '{ "category_list": ["面膜"], "goods_type": "old", "safety_stock_days": 7 }' },
  { icon: "🤖", title: "AI补货分析", desc: "计算缺口、优先级和建议量", tone: "amber", engine: "HTTP Request + LLM Parser", endpoint: "/api/v1/n8n/webhook/ai-analysis", input: "sku_list, text_filter, human_override", output: "suggestions", config: "根据安全库存、可售天数、采购规则和飞书文本指令生成建议；文本指令优先级高于自动计算。", sample: '{ "text_filter": "护肤品不采购", "sku_list": [] }' },
  { icon: "👤", title: "人工审核", desc: "采购负责人确认/调整数量", tone: "violet", engine: "Backend Review API", endpoint: "/api/v1/n8n/webhook/create-review", input: "suggestions", output: "review_id", config: "将 AI 建议写入审核单，支持审核人调整最终采购量、驳回并重新计算。", sample: '{ "suggestions": [], "trigger_type": "manual" }' },
  { icon: "🧾", title: "生成采购记录", desc: "写入采购台账并同步财务", tone: "green", engine: "HTTP Request", endpoint: "/api/v1/n8n/webhook/write-record", input: "review_id, approved_items", output: "procurement_records", config: "审核通过后生成采购记录，后续可同步预算校验、采购单和财务模块。", sample: '{ "review_id": "REV-20260803-001" }' },
  { icon: "📣", title: "飞书通知", desc: "推送审批结果和待办提醒", tone: "red", engine: "Feishu Bot", endpoint: "/api/v1/n8n/webhook/notify", input: "review_id, status, items", output: "feishu message result", config: "复用飞书机器人通知能力，向采购负责人或业务群推送审批卡片。", sample: '{ "review_id": "REV-20260803-001", "status": "approved" }' }
];

const customWorkflowNodes = [
  { key: "inquiry", icon: "🌍", title: "海外询盘接入", desc: "阿里/TikTok/表单/Webhook", tone: "blue", engine: "n8n Webhook / Platform Adapter", endpoint: "/webhook/custom-trade/inquiry", input: "platform, customer_name, country, message, attachments", output: "normalized inquiry", config: "阿里、TikTok、官网表单先经过 Adapter 统一字段，再进入美妆 OEM/ODM 非标项目流程。", sample: '{ "platform": "Alibaba", "customer_name": "Bella Beauty LLC", "country": "United States", "message": "We need hydrating brightening serum, 30ml bottle, 5000 pcs." }' },
  { key: "parse", icon: "🌐", title: "AI翻译抽取", desc: "翻译并抽取品类/功效/规格/数量", tone: "teal", engine: "LLM API / HTTP Request", endpoint: "/api/v1/custom-trade/webhook/parse-inquiry", input: "raw inquiry", output: "project_type, product_category, efficacy_claims, spec, quantity", config: "调用大模型翻译询盘并提炼客户非标需求，非标流程不读取成品库存。", sample: '{ "message": "OEM private label hydrating serum 30ml, 5000 pcs." }' },
  { key: "project", icon: "📋", title: "项目台账建档", desc: "写入飞书多维表格/本地台账", tone: "amber", engine: "Feishu Bitable / JSON Ledger", endpoint: "/api/v1/custom-trade/webhook/create-project", input: "parsed inquiry", output: "project_id", config: "前期使用本地 JSON 快速演示，稳定后替换为飞书多维表格项目台账。", sample: '{ "customer_name": "Bella Beauty LLC", "project_type": "美妆护肤品 OEM/ODM 定制", "quantity": 5000 }' },
  { key: "assign", icon: "👔", title: "自动分配销售", desc: "按负载分派销售跟进", tone: "violet", engine: "Assignment Rule", endpoint: "/api/v1/custom-trade/webhook/assign-sales", input: "project profile", output: "owner", config: "根据销售当前项目负载自动分配，人工负责成交判断和客户沟通。", sample: '{ "country": "United States", "product_category": "精华液定制" }' },
  { key: "sales_gate", icon: "🚦", title: "销售人工确认", desc: "确认需求完整后再流转", tone: "blue", engine: "Feishu Approval Card", endpoint: "/api/v1/custom-trade/sales-review/callback", input: "project_id, sales decision", output: "approved / rejected", config: "销售点击确认后，系统才会生成BOM草案并推送给工艺主管审核。", sample: '{ "project_id": "ODM-20260804-001", "approved": true }' },
  { key: "bom", icon: "🧪", title: "工艺审核BOM", desc: "研发/工艺审核AI草案", tone: "green", engine: "Feishu Approval Card", endpoint: "/api/v1/custom-trade/webhook/notify-process-review", input: "project_id, bom_draft", output: "approved / rejected", config: "AI 只生成前置建议，BOM 必须经工艺主管点击通过后，采购才能生成订单。", sample: '{ "project_id": "ODM-20260804-001", "approved": true }' }
];

const tabs = [
  { key: "inventory", label: "库存列表" },
  { key: "review", label: "AI建议审核" },
  { key: "orders", label: "采购记录" },
  { key: "history", label: "执行历史" }
];
const activeTab = ref("inventory");
const autoPopNotice = ref("");
const bitableTasks = ref([]);

const inventoryList = ref([]);
const inventoryLoading = ref(false);
const skuFilter = ref("");
const categoryFilter = ref("");
const warehouseFilter = ref("");

const normalizeInventoryItem = (item) => {
  const currentStock = Number(item.current_stock ?? 0);
  const safetyStock = Number(item.safety_stock ?? 0);
  const inTransit = Number(item.in_transit ?? 0);
  return {
    ...item,
    current_stock: currentStock,
    safety_stock: safetyStock,
    in_transit: inTransit,
    gap: Math.max(0, safetyStock - currentStock - inTransit),
    cost: Number(item.unit_cost ?? item.cost ?? 0).toFixed(2)
  };
};

async function loadInventory() {
  inventoryLoading.value = true;
  try {
    const res = await fetch("/api/v1/procurement/inventory");
    const json = await readJsonSafely(res);
    inventoryList.value = (json.data || []).map(normalizeInventoryItem);
  } catch (e) {
    console.warn("库存列表加载失败:", e);
    inventoryList.value = [];
  } finally {
    inventoryLoading.value = false;
  }
}

const categories = computed(() => [...new Set(inventoryList.value.map(i => i.category).filter(Boolean))]);
const filteredInventory = computed(() => {
  const keyword = skuFilter.value.trim().toLowerCase();
  return inventoryList.value.filter((item) => {
    const matchKeyword = !keyword || [item.sku, item.name].some(v => String(v || "").toLowerCase().includes(keyword));
    const matchCategory = !categoryFilter.value || item.category === categoryFilter.value;
    const matchWarehouse = !warehouseFilter.value || item.warehouse === warehouseFilter.value;
    return matchKeyword && matchCategory && matchWarehouse;
  });
});

const reviewList = ref([]);
const reviewLoading = ref(false);
const reviewStatusFilter = ref("pending");
const reviewDetail = ref(null);
const showReviewDialog = ref(false);
const showRejectReason = ref(false);
const rejectReason = ref("");
const approving = ref(false);
const detailExpanded = ref(false);
const currentApprover = ref("采购主管");
const approverOptions = ["采购主管"];
const reviewStatusLabelMap = {
  pending: "待审核",
  approved: "已通过",
  rejected: "已驳回",
  processed: "已处理"
};
const reviewStatusColorMap = {
  pending: "#d97706",
  approved: "#16a34a",
  rejected: "#c45757",
  processed: "#2563eb"
};

async function loadReviews() {
  reviewLoading.value = true;
  try {
    const status = reviewStatusFilter.value === "all" ? "" : reviewStatusFilter.value;
    const url = status
      ? `/api/v1/procurement/review/list?status=${encodeURIComponent(status)}`
      : "/api/v1/procurement/review/list?status=all";
    const res = await fetch(url);
    const json = await readJsonSafely(res);
    reviewList.value = json.data || [];
  } catch (e) {
    console.warn("审核列表加载失败:", e);
    reviewList.value = [];
  } finally {
    reviewLoading.value = false;
  }
}

async function openReviewDetail(reviewId) {
  const res = await fetch(`/api/v1/procurement/review/detail/${encodeURIComponent(reviewId)}`);
  const json = await readJsonSafely(res);
  if (json.code !== 200 || !json.data) {
    triggerResult.value = `审核单 ${reviewId} 加载失败：${json.msg || json.message || "未找到详情"}`;
    return;
  }
  reviewDetail.value = {
    ...json.data,
    feishu_text: latestStandardTextFilter.value,
    items: (json.data.items || []).map(item => ({
      ...item,
      editable_qty: Number(item.human_modified_qty ?? item.ai_suggested_qty ?? 0)
    }))
  };
  detailExpanded.value = false;
  showRejectReason.value = false;
  rejectReason.value = "";
  showReviewDialog.value = true;
  autoPopNotice.value = `已打开 ${reviewId} 的 AI 补货建议`;
  setTimeout(() => { autoPopNotice.value = ""; }, 5000);
}

function closeReviewDialog() {
  showReviewDialog.value = false;
  reviewDetail.value = null;
  showRejectReason.value = false;
  rejectReason.value = "";
}

async function syncReviewItemQuantities() {
  if (!reviewDetail.value?.items?.length) return;
  const changedItems = reviewDetail.value.items.filter(item => Number(item.editable_qty) !== Number(item.human_modified_qty ?? item.ai_suggested_qty ?? 0));
  await Promise.all(changedItems.map(item => fetch("/api/v1/procurement/review/modify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      review_id: reviewDetail.value.review_id,
      sku: item.sku,
      new_quantity: Number(item.editable_qty || 0),
      reason: "页面人工调整"
    })
  })));
}

async function approveReview() {
  if (!reviewDetail.value) return;
  const reviewId = reviewDetail.value.review_id;
  approving.value = true;
  try {
    await syncReviewItemQuantities();
    const res = await fetch("/api/v1/procurement/review/approve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        review_id: reviewId,
        approver: currentApprover.value,
        comment: "页面审核通过"
      })
    });
    const json = await readJsonSafely(res);
    if (json.code === 200) {
      triggerResult.value = `审核单 ${reviewId} 已通过，采购单和财务复核将在后台继续执行`;
      closeReviewDialog();
      setTimeout(() => {
        loadReviews();
        loadProcurementRecords();
      }, 1500);
    } else {
      triggerResult.value = `审核失败：${json.msg || json.message || "未知错误"}`;
    }
  } catch (e) {
    triggerResult.value = `审核失败：${e.message || e}`;
  } finally {
    approving.value = false;
  }
}

async function rejectReview() {
  if (!reviewDetail.value) return;
  if (!showRejectReason.value) {
    showRejectReason.value = true;
    return;
  }
  await syncReviewItemQuantities();
  const res = await fetch("/api/v1/procurement/review/reject", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      review_id: reviewDetail.value.review_id,
      approver: currentApprover.value,
      reason: rejectReason.value || "页面驳回"
    })
  });
  const json = await readJsonSafely(res);
  if (json.code === 200) {
    triggerResult.value = `审核单 ${reviewDetail.value.review_id} 已驳回`;
    closeReviewDialog();
    await loadReviews();
  } else {
    triggerResult.value = `驳回失败：${json.msg || json.message || "未知错误"}`;
  }
}

function downloadReviewExcel() {
  if (!reviewDetail.value) return;
  const rows = (reviewDetail.value.items || []).map(item => ({
    SKU: item.sku,
    商品: item.sku_name,
    分类: item.category,
    当前库存: item.current_stock,
    安全库存: item.safety_stock,
    日均销量: item.daily_sales_avg,
    AI建议量: item.ai_suggested_qty,
    最终采购量: item.editable_qty,
    建议理由: item.reason
  }));
  const worksheet = XLSX.utils.json_to_sheet(rows);
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, "AI补货建议");
  XLSX.writeFile(workbook, `${reviewDetail.value.review_id}_AI补货建议.xlsx`);
}

const procurementRecords = ref([]);
const recordsLoading = ref(false);
const recordStatusFilter = ref("");
const recordStatusLabels = {
  approved: "审批通过",
  ordered: "已下单",
  completed: "已完成",
  rejected: "已驳回"
};
const recordStatusColors = {
  approved: "#2563eb",
  ordered: "#d97706",
  completed: "#16a34a",
  rejected: "#c45757"
};

async function loadProcurementRecords() {
  recordsLoading.value = true;
  try {
    const params = new URLSearchParams({ limit: "100" });
    if (recordStatusFilter.value) params.set("status", recordStatusFilter.value);
    const res = await fetch(`/api/v1/procurement/finance/records?${params.toString()}`);
    const json = await readJsonSafely(res);
    procurementRecords.value = json.data || [];
  } catch (e) {
    console.warn("采购记录加载失败:", e);
    procurementRecords.value = [];
  } finally {
    recordsLoading.value = false;
  }
}

const filteredRecords = computed(() => procurementRecords.value);

const runHistory = ref([]);
const historyLoading = ref(false);

async function loadExecutions() {
  if (!n8nWorkflowId.value) {
    runHistory.value = [];
    return;
  }
  historyLoading.value = true;
  try {
    const res = await fetch(`/gateway/workflow/${encodeURIComponent(n8nWorkflowId.value)}/executions?limit=20`);
    const json = await readJsonSafely(res);
    runHistory.value = (json.data || []).map(item => ({
      id: item.id,
      trigger: item.mode || item.trigger || "manual",
      time: (item.startedAt || item.createdAt || "").replace("T", " ").substring(0, 16),
      status: item.status || (item.finished ? "success" : "running"),
      stoppedAt: (item.stoppedAt || "").replace("T", " ").substring(0, 16)
    }));
  } catch (e) {
    console.warn("执行历史加载失败:", e);
    runHistory.value = [];
  } finally {
    historyLoading.value = false;
  }
}
</script>

<template>
  <div class="biz-page">
    <section class="biz-top">
      <div class="top-header">
        <div class="top-title">
          <h3>采购补货自动化工作流</h3>
          <span class="n8n-badge" :class="{ online: n8nOnline }">
            {{ n8nLoading ? '检测中...' : n8nOnline ? 'n8n 在线' : 'n8n 离线' }}
          </span>
        </div>
        <div class="top-actions">
          <button class="btn-s btn-outline" @click="checkN8nStatus">刷新状态</button>
        </div>
      </div>

      <Transition name="fade">
        <div v-if="triggerResult" class="trigger-result" :class="{ success: !triggerResult.includes('失败'), error: triggerResult.includes('失败') }">
          {{ triggerResult }}
        </div>
      </Transition>

      <div v-if="!n8nOnline && !n8nLoading" class="n8n-offline-banner">
        <div class="offline-icon">!</div>
        <div class="offline-text">
          <strong>n8n 工作流引擎未启动</strong>
          <p>请先在项目根目录运行 <code>.venv\Scripts\python start_agents.py</code> 一键启动所有服务。</p>
        </div>
        <button class="btn-s btn-blue" @click="checkN8nStatus">重新检测</button>
      </div>

      <div v-if="n8nOnline" class="workflow-board">
        <div class="workflow-board-head">
          <div>
            <span class="workflow-kicker">N8N ORCHESTRATION</span>
            <h4>工作流编排总览</h4>
            <p>页面内固定展示两条并行业务流程，执行与导入按钮放在对应工作流右上角，便于面试演示。</p>
          </div>
        </div>

        <div class="flow-lane standard">
          <div class="lane-title">
            <div>
              <strong>美妆标品采购补货工作流</strong>
              <span>读取库存 -> AI建议 -> 人工审核 -> 采购记录 -> 飞书通知</span>
            </div>
            <div class="lane-actions">
              <button class="btn-s btn-green" @click="triggerWorkflow" :disabled="!n8nOnline || triggering">
                {{ triggering ? '触发中...' : '触发采购补货' }}
              </button>
            </div>
          </div>
          <div class="flow-track">
            <template v-for="(node, index) in standardWorkflowNodes" :key="node.title">
              <div class="flow-node" :class="node.tone">
                <div class="node-icon">{{ node.icon }}</div>
                <div class="node-copy">
                  <strong>{{ node.title }}</strong>
                  <span>{{ node.desc }}</span>
                </div>
              </div>
              <div v-if="index < standardWorkflowNodes.length - 1" class="flow-arrow">-></div>
            </template>
          </div>
        </div>

        <!-- 美妆OEM/ODM非标定制项目工作流：已按需求隐藏（v-if="false"），如需恢复改为 true -->
        <div class="flow-lane custom" v-if="false">
          <div class="lane-title">
            <div>
              <strong>美妆OEM/ODM非标定制项目工作流</strong>
              <span>海外询盘 -> AI提取 -> 项目建档 -> 自动分配销售 -> 销售人工确认 -> 工艺审核BOM -> 采购计划</span>
            </div>
            <div class="lane-actions">
              <button class="btn-s btn-green" @click="triggerCustomTradeDemo" :disabled="!n8nOnline || customTradeTriggering">
                {{ customTradeTriggering ? '触发中...' : '触发非标询盘演示' }}
              </button>
              <button class="btn-s btn-blue" @click="openN8nEditor" :disabled="!n8nOnline">查看 n8n</button>
            </div>
          </div>
          <div class="flow-track">
            <template v-for="(node, index) in customWorkflowNodes" :key="node.title">
              <div class="flow-node" :class="node.tone">
                <div class="node-icon">{{ node.icon }}</div>
                <div class="node-copy">
                  <strong>{{ node.title }}</strong>
                  <span>{{ node.desc }}</span>
                </div>
              </div>
              <div v-if="index < customWorkflowNodes.length - 1" class="flow-arrow">-></div>
            </template>
          </div>
        </div>

      </div>
    </section>

    <section class="biz-bottom">
      <div class="bottom-header">
        <h3>采购库存</h3>
        <span class="left-subtitle">实时库存与补货管理</span>
        <Transition name="fade">
          <span v-if="autoPopNotice" class="auto-pop-notice">{{ autoPopNotice }}</span>
        </Transition>
      </div>

      <div class="tabs">
        <button v-for="tab in tabs" :key="tab.key" class="tab-btn" :class="{ active: activeTab === tab.key }" @click="activeTab = tab.key">
          {{ tab.label }}
        </button>
      </div>

      <div v-if="activeTab === 'inventory'" class="tab-content">
        <div class="filter-bar">
          <input v-model="skuFilter" class="input" placeholder="搜索 SKU / 名称" />
          <select v-model="categoryFilter" class="input">
            <option value="">全部类目</option>
            <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
          </select>
          <select v-model="warehouseFilter" class="input">
            <option value="">全部仓库</option>
            <option value="华南仓">华南仓</option>
            <option value="华东仓">华东仓</option>
          </select>
        </div>
        <div v-if="inventoryLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll">
          <table class="data-table">
            <thead><tr><th>SKU</th><th>商品名称</th><th>分类</th><th>库存</th><th>在途</th><th>安全库存</th><th>缺口</th><th>仓库</th><th>成本</th></tr></thead>
            <tbody>
              <tr v-for="item in filteredInventory" :key="item.sku">
                <td><code>{{ item.sku }}</code></td><td class="cell-name">{{ item.name }}</td><td><span class="tag">{{ item.category }}</span></td><td><strong>{{ item.current_stock }}</strong></td><td>{{ item.in_transit }}</td><td>{{ item.safety_stock }}</td><td><span :class="item.gap > 0 ? 'text-red' : 'text-green'">{{ item.gap }}</span></td><td>{{ item.warehouse }}</td><td>RMB {{ item.cost }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!filteredInventory.length" class="history-empty"><p>暂无库存数据</p><small>请检查库存数据源或筛选条件</small></div>
        </div>
      </div>

      <div v-if="activeTab === 'review'" class="tab-content">
        <div class="filter-bar">
          <select v-model="reviewStatusFilter" class="input" @change="loadReviews"><option value="processed">已处理</option><option value="approved">已通过</option><option value="rejected">已驳回</option><option value="all">全部（含待审核）</option></select>
          <button class="btn-xs-refresh" @click="loadReviews">刷新</button><span class="review-hint">新的待审核记录会自动弹窗，也可以手动刷新。</span>
        </div>
        <div v-if="reviewLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll"><table class="data-table"><thead><tr><th>批次ID</th><th>状态</th><th>SKU数</th><th>建议总量</th><th>触发方式</th><th>时间</th><th>操作</th></tr></thead><tbody><tr v-for="r in reviewList" :key="r.review_id"><td><code>{{ r.review_id }}</code></td><td><span class="badge-o" :style="{ color: reviewStatusColorMap[r.status], borderColor: reviewStatusColorMap[r.status] }">{{ reviewStatusLabelMap[r.status] || r.status }}</span></td><td>{{ r.suggestion_count }}</td><td>{{ r.total_suggested_qty?.toLocaleString() }} 件</td><td><span class="tag">{{ r.trigger_type === 'manual' ? '手动' : '定时' }}</span></td><td class="text-gray">{{ r.created_at?.replace('T',' ').substring(0,16) }}</td><td><button class="btn-xs-detail" @click="openReviewDetail(r.review_id)">{{ r.status === 'pending' ? '审核' : '查看' }}</button></td></tr></tbody></table><div v-if="!reviewList.length" class="history-empty"><p>暂无审核记录</p><small>触发工作流后，审核记录会显示在这里</small></div></div>
      </div>

      <div v-if="activeTab === 'orders'" class="tab-content">
        <div class="filter-bar"><select v-model="recordStatusFilter" class="input" @change="loadProcurementRecords"><option value="">全部状态</option><option value="approved">审批通过</option><option value="completed">已完成</option><option value="ordered">已下单</option><option value="rejected">已驳回</option></select><button class="btn-xs-refresh" @click="loadProcurementRecords">刷新</button><span class="review-hint">审核通过后自动生成采购记录。</span></div>
        <div v-if="recordsLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll"><table class="data-table"><thead><tr><th>采购单号</th><th>审核单号</th><th>SKU</th><th>商品</th><th>分类</th><th>数量</th><th>单价</th><th>总额</th><th>状态</th><th>审核人</th><th>时间</th></tr></thead><tbody><tr v-for="r in filteredRecords" :key="r.record_id || r.id"><td><code style="color:#2563eb">{{ r.record_id }}</code></td><td><code>{{ r.review_id }}</code></td><td><code>{{ r.sku }}</code></td><td class="cell-name">{{ r.sku_name }}</td><td><span class="tag">{{ r.category }}</span></td><td><strong>{{ r.quantity }}</strong></td><td>RMB {{ r.unit_cost?.toFixed(2) || '-' }}</td><td><strong style="color:#14786c">RMB {{ r.total_cost?.toLocaleString() || '-' }}</strong></td><td><span class="badge-o" :style="{ color: recordStatusColors[r.approval_status], borderColor: recordStatusColors[r.approval_status] }">{{ recordStatusLabels[r.approval_status] || r.approval_status }}</span></td><td>{{ r.approver || '-' }}</td><td class="text-gray">{{ r.created_at?.replace('T',' ').substring(0,16) }}</td></tr></tbody></table><div v-if="!filteredRecords.length" class="history-empty"><p>暂无采购记录</p><small>审核通过后会自动生成采购记录</small></div></div>
      </div>

      <div v-if="activeTab === 'history'" class="tab-content">
        <div class="filter-bar"><button class="btn-xs-refresh" @click="loadExecutions">刷新历史</button><span class="review-hint">展示采购补货工作流执行历史。</span></div>
        <div v-if="historyLoading" class="history-loading">加载中...</div>
        <div v-else class="table-scroll"><table class="data-table"><thead><tr><th>ID</th><th>触发方式</th><th>开始时间</th><th>状态</th><th>结束时间</th></tr></thead><tbody><tr v-for="r in runHistory" :key="r.id"><td><code>{{ r.id }}</code></td><td>{{ r.trigger }}</td><td>{{ r.time }}</td><td><span class="badge" :class="r.status === 'success' ? 'bg-green' : r.status === 'running' ? 'bg-blue' : 'bg-red'">{{ r.status === 'success' ? '成功' : r.status === 'running' ? '运行中' : '失败' }}</span></td><td class="text-gray">{{ r.stoppedAt || '-' }}</td></tr></tbody></table><div v-if="!runHistory.length" class="history-empty"><p>暂无执行记录</p><small>工作流执行后，历史记录会显示在这里</small></div></div>
      </div>
    </section>

    <Teleport to="body">
      <div v-if="showReviewDialog" class="modal-mask">
        <div class="review-modal">
          <div class="modal-header">
            <h3>审核详情 — {{ reviewDetail?.review_id }}</h3>
            <button class="modal-close" @click="closeReviewDialog">&times;</button>
          </div>
          <div v-if="reviewDetail" class="modal-body">
            <div class="review-meta">
              <span class="badge-o pending">{{ reviewStatusLabelMap[reviewDetail.status] || reviewDetail.status }}</span>
              <label>审核人：</label>
              <select v-model="currentApprover" class="approver-select">
                <option v-for="a in approverOptions" :key="a" :value="a">{{ a }}</option>
              </select>
              <span>触发：{{ reviewDetail.trigger_type === 'manual' ? '手动' : '定时' }}</span>
              <span>创建：{{ reviewDetail.created_at?.replace('T',' ') }}</span>
              <button class="btn-s btn-outline btn-download" @click="downloadReviewExcel">下载 Excel 报表</button>
            </div>

            <div class="review-top-summary">
              <div class="review-stat-card">
                <strong>{{ reviewDetail.total_suggested_qty?.toLocaleString() || 0 }}</strong>
                <span>采购总件数</span>
              </div>
              <div class="review-feishu-box">
                <label>飞书文本内容</label>
                <p>{{ reviewDetail.feishu_text || '本次触发未读取到飞书文本任务，按库存安全线自动计算。' }}</p>
              </div>
            </div>

            <div class="detail-table-header" @click="detailExpanded = !detailExpanded" style="cursor:pointer; user-select:none;">
              <h4>采购明细数据</h4>
              <span class="expand-toggle">{{ detailExpanded ? '收起' : `展开完整列表（${reviewDetail.items?.length || 0} 条）` }}</span>
            </div>
            <div v-if="detailExpanded">
              <table class="data-table review-detail-table">
                <thead><tr><th>SKU</th><th>商品</th><th>分类</th><th>当前库存</th><th>安全库存</th><th>日均销量</th><th>可售天数</th><th>AI建议量</th><th>最终采购量</th><th>建议理由</th></tr></thead>
                <tbody>
                  <tr v-for="item in reviewDetail.items" :key="item.sku">
                    <td><code>{{ item.sku }}</code></td><td class="cell-name">{{ item.sku_name }}</td><td><span class="tag">{{ item.category }}</span></td><td>{{ item.current_stock }}</td><td>{{ item.safety_stock }}</td><td>{{ item.daily_sales_avg }}</td><td>{{ item.current_stock && item.daily_sales_avg ? Math.round(item.current_stock / item.daily_sales_avg) : '-' }}</td><td><strong>{{ item.ai_suggested_qty }}</strong></td><td><input v-if="reviewDetail.status === 'pending'" type="number" class="input-qty" v-model.number="item.editable_qty" min="0" /><span v-else>{{ item.human_modified_qty || item.ai_suggested_qty }}</span></td><td class="cell-reason">{{ item.reason }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div v-if="reviewDetail.status === 'pending' && !showRejectReason" class="review-actions">
              <button class="btn-s btn-blue" :disabled="approving" @click="approveReview">{{ approving ? "审核中..." : "审核通过" }}</button>
              <button class="btn-s btn-red" @click="rejectReview">驳回</button>
            </div>
            <div v-if="showRejectReason && reviewDetail.status === 'pending'" class="reject-box">
              <label>驳回原因：</label>
              <textarea v-model="rejectReason" class="reject-textarea" rows="2" placeholder="例如：当前资金紧张，部分 SKU 缓采。"></textarea>
              <div class="reject-mod-hint">如需调整采购量，可直接在明细表的最终采购量列修改。</div>
              <div class="reject-btns">
                <button class="btn-s btn-red" @click="rejectReview">驳回并重新触发</button>
                <button class="btn-s btn-outline" @click="showRejectReason = false; rejectReason = ''">取消</button>
              </div>
            </div>
            <div v-if="reviewDetail.status !== 'pending'" class="review-actions">
              <p class="text-gray">审核结果：{{ reviewDetail.status === 'approved' ? '已通过' : '已驳回' }}，审核人：{{ reviewDetail.approver || '-' }}，意见：{{ reviewDetail.comment || '无' }}</p>
            </div>
          </div>
          <div v-else class="modal-body">加载失败，请重试</div>
        </div>
      </div>
    </Teleport>
  </div>
</template>
<style scoped>
.biz-page { display: flex; flex-direction: column; min-height: 100%; background: #f5f5f7; overflow: auto; }

/* 鈺愨晲鈺?椤堕儴锛氬伐浣滄祦 鈺愨晲鈺?*/
.biz-top { display: flex; flex-direction: column; background: #fafbfc; border-bottom: 2px solid #e8e8ec; padding: 14px 20px; gap: 10px; flex-shrink: 0; }
.top-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px; }
.top-title { display: flex; align-items: center; gap: 8px; }
.top-title h3 { margin: 0; font-size: 16px; color: #1e293b; }
.top-actions { display: flex; gap: 6px; flex-wrap: wrap; }

/* 鈺愨晲鈺?搴曢儴锛氬簱瀛樻ā鍧?鈺愨晲鈺?*/
.biz-bottom { display: flex; flex-direction: column; min-height: 420px; background: #fff; }
.bottom-header { padding: 14px 20px 0; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.bottom-header h3 { margin: 0; font-size: 16px; color: #1e293b; }
.left-subtitle { font-size: 12px; color: #94a3b8; }

/* 鑷姩寮圭獥鎻愮ず */
.auto-pop-notice { font-size: 12px; color: #2563eb; background: rgba(37,99,235,0.08); padding: 4px 12px; border-radius: 6px; font-weight: 500; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.5s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

.tabs { display: flex; gap: 4px; padding: 10px 20px; border-bottom: 1px solid #f1f5f9; overflow-x: auto; flex-shrink: 0; }
.tab-btn { padding: 7px 16px; border-radius: 8px; border: none; background: transparent; font-size: 13px; color: #64748b; cursor: pointer; transition: all 150ms; }
.tab-btn:hover { background: #f1f5f9; }
.tab-btn.active { background: #2563eb; color: #fff; font-weight: 600; }
.tab-content { display: flex; flex-direction: column; min-height: 0; padding: 0 20px 12px; }

.filter-bar { display: flex; gap: 8px; padding: 10px 0; align-items: center; flex-wrap: wrap; }
.input { padding: 7px 12px; border-radius: 8px; border: 1px solid #e2e8f0; background: #fff; font-size: 12px; color: #334155; flex: 1; min-width: 0; }
.input:focus { outline: none; border-color: #2563eb; }
.table-scroll { flex: 1; overflow: auto; border: 1px solid #f1f5f9; border-radius: 8px; }
.data-table { width: 100%; min-width: 880px; border-collapse: collapse; font-size: 12px; }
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

/* 瀹℃牳鍒楄〃鎻愮ず */
.review-hint { font-size: 11px; color: #94a3b8; white-space: nowrap; }

/* 鎸夐挳 */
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
.workflow-board {
  margin-top: 8px;
  padding: 20px;
  border-radius: 18px;
  border: 1px solid #e2e8f0;
  background:
    radial-gradient(circle at 18% 20%, rgba(20,120,108,0.13), transparent 24%),
    radial-gradient(circle at 82% 8%, rgba(37,99,235,0.12), transparent 28%),
    linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
  box-shadow: 0 18px 50px rgba(15, 23, 42, 0.08);
  overflow: hidden;
}
.workflow-board-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}
.workflow-kicker {
  display: inline-block;
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.12em;
  color: #14786c;
  text-transform: uppercase;
}
.workflow-board-head h4 {
  margin: 0;
  font-size: 20px;
  color: #0f172a;
}
.workflow-board-head p {
  margin: 6px 0 0;
  font-size: 13px;
  color: #64748b;
}
.flow-lane {
  margin-top: 16px;
  padding: 16px;
  border-radius: 16px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  background: rgba(255, 255, 255, 0.84);
}
.flow-lane.standard { box-shadow: inset 4px 0 0 #2563eb; }
.flow-lane.custom { box-shadow: inset 4px 0 0 #14786c; }
.lane-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.lane-title strong {
  font-size: 15px;
  color: #0f172a;
}
.lane-title span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}
.lane-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.flow-track {
  display: grid;
  grid-template-columns: repeat(6, minmax(128px, 1fr));
  align-items: stretch;
  gap: 10px;
}
.flow-node {
  position: relative;
  min-height: 112px;
  padding: 14px 12px;
  border-radius: 14px;
  border: 1px solid #e2e8f0;
  background: #fff;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
  text-align: left;
}
.node-icon {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  margin-bottom: 10px;
  background: #f1f5f9;
  font-size: 18px;
}
.node-copy {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.node-copy strong {
  font-size: 13px;
  color: #0f172a;
}
.node-copy span {
  font-size: 11px;
  line-height: 1.45;
  color: #64748b;
}
.flow-node.blue .node-icon { background: #dbeafe; color: #2563eb; }
.flow-node.teal .node-icon { background: #ccfbf1; color: #14786c; }
.flow-node.amber .node-icon { background: #fef3c7; color: #b45309; }
.flow-node.violet .node-icon { background: #ede9fe; color: #6d28d9; }
.flow-node.green .node-icon { background: #dcfce7; color: #15803d; }
.flow-node.red .node-icon { background: #fee2e2; color: #c45757; }
.flow-arrow {
  display: none;
}
.workflow-note {
  margin-top: 16px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.04);
  color: #475569;
  font-size: 12px;
  line-height: 1.7;
}

@media (max-width: 1280px) {
  .flow-track {
    grid-template-columns: repeat(3, minmax(150px, 1fr));
  }
}

@media (max-width: 760px) {
  .workflow-board {
    padding: 14px;
  }

  .workflow-board-head {
    flex-direction: column;
  }

  .flow-track {
    grid-template-columns: 1fr;
  }

  .flow-node {
    min-height: auto;
  }

  .node-config-grid {
    grid-template-columns: 1fr;
  }

  .node-config-overlay {
    padding: 10px;
  }
}

/* 鎵ц鍘嗗彶 */
.history-loading { padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; }
.history-empty { padding: 24px; text-align: center; }
.history-empty p { margin: 0; font-size: 13px; color: #94a3b8; }
.history-empty small { font-size: 11px; color: #cbd5e1; }

/* 瀹℃牳璇︽儏鎸夐挳 */
.btn-xs-detail { padding: 3px 10px; border-radius: 5px; border: 1px solid #2563eb; background: rgba(37,99,235,0.06); font-size: 11px; color: #2563eb; cursor: pointer; font-weight: 600; }
.btn-xs-detail:hover { background: #2563eb; color: #fff; }
.btn-xs-refresh { padding: 3px 10px; border-radius: 5px; border: 1px solid #e2e8f0; background: #fff; font-size: 11px; color: #64748b; cursor: pointer; }
.btn-xs-refresh:hover { background: #f1f5f9; }

/* 妯℃€佸脊绐?*/
.modal-mask { position: fixed; inset: 0; background: rgba(15,23,42,0.48); z-index: 9999; display: flex; align-items: center; justify-content: center; padding: 20px; box-sizing: border-box; }
.review-modal { background: #fff; border-radius: 12px; width: min(1180px, 96vw); max-height: 90dvh; display: flex; flex-direction: column; box-shadow: 0 20px 60px rgba(15,23,42,0.28); overflow: hidden; }
.review-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; font-size: 12px; color: #64748b; }
.review-top-summary { display: grid; grid-template-columns: 160px 1fr; gap: 12px; margin-bottom: 12px; }
.review-stat-card { display: grid; place-items: center; padding: 14px 12px; border-radius: 10px; border: 1px solid #bfdbfe; background: #eff6ff; }
.review-stat-card strong { font-size: 26px; color: #2563eb; line-height: 1.1; }
.review-stat-card span { margin-top: 4px; font-size: 12px; color: #64748b; }
.review-feishu-box { padding: 12px 14px; border-radius: 10px; border: 1px solid #bbf7d0; background: #f0fdf4; }
.review-feishu-box label { display: block; margin-bottom: 6px; font-size: 12px; font-weight: 700; color: #14786c; }
.review-feishu-box p { margin: 0; font-size: 13px; line-height: 1.7; color: #334155; }
.approver-select { padding: 5px 9px; border-radius: 6px; border: 1px solid #e2e8f0; font-size: 12px; color: #334155; background: #fff; }
.badge-o.pending { color: #d97706; border-color: #d97706; }
.reject-box { margin-top: 12px; padding: 14px; background: #fff8f8; border: 1px solid #f4cccc; border-radius: 8px; }
.reject-box label { display: block; font-size: 12px; color: #c45757; font-weight: 600; margin-bottom: 8px; }
.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 9999; display: flex; align-items: center; justify-content: center; }
.modal-box { background: #fff; border-radius: 12px; width: 92vw; max-width: 1180px; max-height: 90dvh; display: flex; flex-direction: column; box-shadow: 0 8px 32px rgba(0,0,0,0.2); }
.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; border-bottom: 1px solid #e8e8ec; }
.modal-header h3 { margin: 0; font-size: 15px; color: #1e293b; }
.modal-close { border: none; background: transparent; font-size: 22px; color: #94a3b8; cursor: pointer; padding: 0 6px; }
.modal-close:hover { color: #c45757; }
.modal-body { flex: 1; min-height: 0; overflow: auto; padding: 16px 20px; }

.review-summary { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; font-size: 12px; color: #64748b; }
.input-sm { padding: 3px 8px; border-radius: 5px; border: 1px solid #e2e8f0; font-size: 12px; }
.review-detail-table { font-size: 11px; min-width: 1080px; }
.review-detail-table th { font-size: 11px; }
.cell-reason { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11px; color: #64748b; }
.input-qty { width: 70px; padding: 3px 6px; border-radius: 5px; border: 1px solid #2563eb; font-size: 12px; text-align: center; }
.review-total { padding: 10px 0; font-size: 14px; color: #1e293b; border-top: 1px solid #e8e8ec; margin-top: 8px; }
.review-actions { display: flex; gap: 10px; align-items: center; padding-top: 10px; }
.review-actions .input { flex: 1; }

/* 椹冲洖鍘熷洜 */
.reject-reason-box { margin-top: 12px; padding: 14px; background: rgba(196,87,87,0.04); border: 1px solid rgba(196,87,87,0.15); border-radius: 8px; }
.reject-reason-box label { display: block; font-size: 12px; color: #c45757; font-weight: 600; margin-bottom: 8px; }

/* 鈺愨晲鈺?AI 缁撴瀯鍖栭噰璐缓璁?鈺愨晲鈺?*/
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

/* 椋炰功浜哄伐浠诲姟鍖哄潡 */
.bitable-tasks-box { margin-bottom: 14px; padding: 14px 16px; border-radius: 12px; background: linear-gradient(135deg, #eff6ff, #f0f9ff); border: 1px solid #bfdbfe; }
.bitable-tasks-header { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.bitable-tasks-header h4 { margin: 0; font-size: 14px; color: #1e40af; }
.bitable-count-tag { font-size: 11px; padding: 2px 8px; border-radius: 10px; background: #dbeafe; color: #1d4ed8; font-weight: 600; }
.bitable-tasks-list { display: flex; flex-direction: column; gap: 6px; }
.bitable-task-item { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 8px; background: rgba(255,255,255,0.8); border: 1px solid #dbeafe; }
.bitable-task-priority.urgent { font-size: 14px; }
.bitable-task-content { flex: 1; font-size: 13px; color: #1e293b; }
.bitable-task-type { font-size: 11px; padding: 2px 6px; border-radius: 6px; background: #e0e7ff; color: #4338ca; }
.bitable-tasks-hint { margin-top: 8px; font-size: 11px; color: #64748b; }

.detail-table-header { display: flex; align-items: center; justify-content: space-between; margin: 14px 0 6px; padding: 8px 12px; border-radius: 8px; background: #f1f5f9; border: 1px solid #e2e8f0; }
.detail-table-header h4 { margin: 0; font-size: 14px; color: #475569; }
.expand-toggle { font-size: 12px; color: #3b82f6; font-weight: 500; }
.reject-textarea { width: 100%; padding: 8px 12px; border-radius: 6px; border: 1px solid #e2e8f0; font-size: 12px; resize: vertical; box-sizing: border-box; }
.reject-textarea:focus { outline: none; border-color: #c45757; }
.reject-btns { display: flex; gap: 8px; margin-top: 8px; }
.reject-mod-hint { font-size: 11px; color: #8b6914; background: #fffbe6; padding: 8px 10px; border-radius: 6px; margin-top: 8px; line-height: 1.5; }
.reject-mod-preview { margin-top: 8px; padding: 8px 10px; background: #fff0f0; border-radius: 6px; font-size: 12px; }
.reject-mod-preview strong { color: #c45757; display: block; margin-bottom: 4px; }
.reject-mod-chip { display: inline-block; background: #fff; border: 1px solid #f0d0d0; border-radius: 4px; padding: 2px 8px; margin: 2px 4px; font-size: 11px; color: #c45757; }

@media (max-width: 768px) {
  .biz-top,
  .bottom-header,
  .tabs,
  .tab-content {
    padding-left: 12px;
    padding-right: 12px;
  }

  .top-header {
    align-items: stretch;
  }

  .top-actions,
  .review-actions {
    align-items: stretch;
    flex-direction: column;
  }

  .filter-bar .input,
  .filter-bar select,
  .filter-bar button {
    width: 100%;
  }

  .n8n-iframe {
    height: 520px;
  }

  .modal-box {
    width: 96vw;
  }

  .review-top-summary {
    grid-template-columns: 1fr;
  }
}
</style>





