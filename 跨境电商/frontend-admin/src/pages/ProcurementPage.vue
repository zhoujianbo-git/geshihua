<script setup>
import { ref, computed } from "vue";

// ── Tab 状态 ──
const activeTab = ref("inventory");
const tabs = [
  { key: "inventory", label: "库存管理" },
  { key: "suggestions", label: "补货建议" },
  { key: "orders", label: "采购订单" },
  { key: "suppliers", label: "供应商管理" },
  { key: "batches", label: "批次效期" },
  { key: "cost", label: "成本分析" }
];

// ── 弹窗状态 ──
const showUploadModal = ref(false);
const showOrderModal = ref(false);
const showSupplierModal = ref(false);
const showGenerateModal = ref(false);
const generatedSuggestions = ref([]);

// ── 库存 Tab ──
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

// ── 补货建议 Tab ──
const suggestionStatusFilter = ref("");
const suggestionsData = ref([
  { suggestion_id: "SUG_001", sku: "TONER-CICA-150ML", sku_name: "积雪草舒缓爽肤水 150ml", current_stock: 120, safety_stock: 500, suggested_quantity: 330, reason: "当前库存120件，在途50件，低于安全库存500件", priority: "urgent", status: "pending", created_at: "2026-07-11 09:00" },
  { suggestion_id: "SUG_002", sku: "MASK-VITAMIN-C", sku_name: "维C亮白面膜 5片装", current_stock: 200, safety_stock: 800, suggested_quantity: 300, reason: "当前库存200件，在途300件，低于安全库存800件", priority: "high", status: "pending", created_at: "2026-07-11 09:00" },
  { suggestion_id: "SUG_003", sku: "LIPSTICK-MATTE-01", sku_name: "哑光口红 #01 正红色", current_stock: 65, safety_stock: 300, suggested_quantity: 135, reason: "当前库存65件，在途100件，低于安全库存300件", priority: "high", status: "approved", created_at: "2026-07-10 14:30" },
  { suggestion_id: "SUG_004", sku: "BODY-LOTION-SHEA-250ML", sku_name: "乳木果身体乳 250ml", current_stock: 90, safety_stock: 400, suggested_quantity: 110, reason: "当前库存90件，在途200件，低于安全库存400件", priority: "normal", status: "pending", created_at: "2026-07-11 09:00" },
  { suggestion_id: "SUG_005", sku: "ESSENCE-NIACINAMIDE-30ML", sku_name: "烟酰胺美白精华 30ml", current_stock: 50, safety_stock: 500, suggested_quantity: 450, reason: "当前库存50件，无在途，远低于安全库存500件", priority: "urgent", status: "pending", created_at: "2026-07-11 09:00" },
  { suggestion_id: "SUG_006", sku: "BOX-GIFT-SET-A", sku_name: "A款礼盒外包装（包材）", current_stock: 180, safety_stock: 500, suggested_quantity: 320, reason: "当前库存180件，无在途，低于安全库存500件", priority: "normal", status: "ordered", created_at: "2026-07-09 10:00" }
]);

const filteredSuggestions = computed(() => {
  if (!suggestionStatusFilter.value) return suggestionsData.value;
  return suggestionsData.value.filter(s => s.status === suggestionStatusFilter.value);
});

// ── 采购订单 Tab ──
const orderStatusFilter = ref("");
const ordersData = ref([
  { order_id: "PO_20260709_0001", supplier: "广州白云美妆代工厂", items: [{ sku: "TONER-CICA-150ML", name: "积雪草舒缓爽肤水", quantity: 500, unit_price: 18.50 }], total_amount: 9250, status: "in_progress", remark: "紧急补货", created_by: "procurement", created_at: "2026-07-09 15:00" },
  { order_id: "PO_20260708_0002", supplier: "义乌鑫美日化用品有限公司", items: [{ sku: "BODY-LOTION-SHEA-250ML", name: "乳木果身体乳", quantity: 400, unit_price: 15.00 }], total_amount: 6000, status: "approved", remark: "", created_by: "procurement", created_at: "2026-07-08 10:30" },
  { order_id: "PO_20260705_0003", supplier: "上海彩尚彩妆原料有限公司", items: [{ sku: "LIPSTICK-MATTE-01", name: "哑光口红 #01", quantity: 300, unit_price: 22.50 }], total_amount: 6750, status: "completed", remark: "常规补货", created_by: "procurement", created_at: "2026-07-05 09:00" }
]);

const filteredOrders = computed(() => {
  if (!orderStatusFilter.value) return ordersData.value;
  return ordersData.value.filter(o => o.status === orderStatusFilter.value);
});

// ── 供应商 Tab ──
const suppliersData = ref([
  { supplier_id: "SUP001", name: "广州白云美妆代工厂", contact: "李经理", phone: "13800138001", categories: ["护肤品", "面膜", "精华液"], overall_score: 85.0, lead_time_days: 15, on_time_rate: 88, status: "active" },
  { supplier_id: "SUP002", name: "上海彩尚彩妆原料有限公司", contact: "王总", phone: "13900139002", categories: ["彩妆", "口红", "眼影"], overall_score: 83.3, lead_time_days: 12, on_time_rate: 92, status: "active" },
  { supplier_id: "SUP003", name: "深圳美包材科技有限公司", contact: "张工", phone: "13700137003", categories: ["包材", "瓶罐", "外盒"], overall_score: 88.3, lead_time_days: 10, on_time_rate: 95, status: "active" },
  { supplier_id: "SUP004", name: "韩国K-Beauty原料株式会社", contact: "朴正勋", phone: "+82-10-1234", categories: ["原料", "精华成分"], overall_score: 76.7, lead_time_days: 25, on_time_rate: 78, status: "active" },
  { supplier_id: "SUP005", name: "义乌鑫美日化用品有限公司", contact: "陈经理", phone: "13600136005", categories: ["护肤品", "身体乳", "护手霜"], overall_score: 86.7, lead_time_days: 8, on_time_rate: 90, status: "active" },
  { supplier_id: "SUP006", name: "法国Provence天然精油有限公司", contact: "Marie Dupont", phone: "+33-4-9100", categories: ["精油", "香氛"], overall_score: 74.0, lead_time_days: 35, on_time_rate: 72, status: "active" }
]);

// ── 批次效期 Tab ──
const batchesData = ref([
  { batch_id: "BAT_001", sku: "MASK-VITAMIN-C", sku_name: "维C亮白面膜 5片装", quantity: 500, production_date: "2025-08-15", expiry_date: "2026-08-15", days_to_expiry: 35, status: "expiring_soon" },
  { batch_id: "BAT_002", sku: "MASK-VITAMIN-C", sku_name: "维C亮白面膜 5片装", quantity: 300, production_date: "2026-03-01", expiry_date: "2027-03-01", days_to_expiry: 233, status: "normal" },
  { batch_id: "BAT_003", sku: "TONER-CICA-150ML", sku_name: "积雪草舒缓爽肤水 150ml", quantity: 800, production_date: "2026-01-10", expiry_date: "2027-01-10", days_to_expiry: 183, status: "normal" },
  { batch_id: "BAT_004", sku: "BODY-LOTION-SHEA-250ML", sku_name: "乳木果身体乳 250ml", quantity: 400, production_date: "2025-07-01", expiry_date: "2026-07-31", days_to_expiry: 20, status: "expiring_soon" },
  { batch_id: "BAT_005", sku: "ESSENCE-NIACINAMIDE-30ML", sku_name: "烟酰胺美白精华 30ml", quantity: 200, production_date: "2025-06-01", expiry_date: "2026-06-01", days_to_expiry: -40, status: "expired" },
  { batch_id: "BAT_006", sku: "PERFUME-FLORAL-50ML", sku_name: "花香调香水 50ml", quantity: 300, production_date: "2026-05-15", expiry_date: "2029-05-15", days_to_expiry: 1039, status: "normal" },
  { batch_id: "BAT_007", sku: "HAND-CREAM-ROSE-75ML", sku_name: "玫瑰护手霜 75ml", quantity: 800, production_date: "2025-10-01", expiry_date: "2026-10-01", days_to_expiry: 82, status: "normal" },
  { batch_id: "BAT_008", sku: "SUNSCREEN-SPF50-60ML", sku_name: "SPF50防晒霜 60ml", quantity: 1500, production_date: "2026-06-01", expiry_date: "2027-06-01", days_to_expiry: 325, status: "normal" }
]);

const expiringBatches = computed(() => batchesData.value.filter(b => b.status === "expiring_soon" || b.status === "expired"));

// ── 成本分析 Tab ──
const costSku = ref("TONER-CICA-150ML");
const costTrendData = ref({
  trend: "rising",
  change_rate: "+5.7%",
  latest_price: 18.50,
  avg_price: 18.10,
  data_points: [
    { month: "2026-01", price: 17.50 },
    { month: "2026-02", price: 17.80 },
    { month: "2026-03", price: 18.00 },
    { month: "2026-04", price: 18.20 },
    { month: "2026-05", price: 18.30 },
    { month: "2026-06", price: 18.50 }
  ]
});
const costVolatility = ref({ min: 17.00, max: 19.50, avg: 18.10, volatility: 0.068, level: "medium" });
const costOptimizations = ref([
  { type: "价格趋势", sku: "TONER-CICA-150ML", suggestion: "该SKU价格连续3个月上涨，建议提前锁价批量采购" },
  { type: "供应商对比", sku: "BODY-LOTION-SHEA-250ML", suggestion: "SUP005报价比SUP001低12%，建议切换供应商" },
  { type: "批量折扣", sku: "MASK-VITAMIN-C", suggestion: "合并采购量达2000件可获8%折扣" }
]);

// ── 表单数据 ──
const newOrderForm = ref({ supplier: "", items_sku: "", items_qty: 100, items_price: 0, remark: "" });
const newSupplierForm = ref({ name: "", contact: "", phone: "", email: "", categories: "", lead_time_days: 15 });

// ── 操作函数 ──
function handleSearch() { /* 触发查询 */ }
function handleExport() { alert("导出报表功能：将当前表格数据导出为Excel"); }
function handleGenerateSuggestions() {
  // 模拟AI生成：扫描库存数据，找出低于安全库存的SKU
  const newSuggestions = inventoryData.value
    .map((item, idx) => {
      const effective = item.current_stock + item.in_transit;
      if (effective >= item.safety_stock) return null;
      const gap = item.safety_stock - effective;
      const ratio = effective / item.safety_stock;
      const priority = ratio < 0.3 ? 'urgent' : ratio < 0.6 ? 'high' : 'normal';
      return {
        temp_id: idx,
        sku: item.sku,
        sku_name: item.name,
        current_stock: item.current_stock,
        in_transit: item.in_transit,
        safety_stock: item.safety_stock,
        suggested_quantity: gap,
        reason: `当前库存${item.current_stock}件，在途${item.in_transit}件，低于安全库存${item.safety_stock}件`,
        priority,
        checked: true
      };
    })
    .filter(Boolean);
  generatedSuggestions.value = newSuggestions;
  showGenerateModal.value = true;
}

function handleApproveGenerated() {
  // 将勾选的生成建议加入正式列表
  const approved = generatedSuggestions.value.filter(s => s.checked);
  approved.forEach(s => {
    const id = `SUG_${String(suggestionsData.value.length + 1).padStart(3, '0')}`;
    suggestionsData.value.push({
      suggestion_id: id,
      sku: s.sku,
      sku_name: s.sku_name,
      current_stock: s.current_stock,
      safety_stock: s.safety_stock,
      suggested_quantity: s.suggested_quantity,
      reason: s.reason,
      priority: s.priority,
      status: 'approved',
      created_at: new Date().toISOString().slice(0, 16).replace('T', ' ')
    });
  });
  showGenerateModal.value = false;
  generatedSuggestions.value = [];
}
function handleApprove(id) { const s = suggestionsData.value.find(x => x.suggestion_id === id); if (s) s.status = "approved"; }
function handleReject(id) { const s = suggestionsData.value.find(x => x.suggestion_id === id); if (s) s.status = "rejected"; }
function handleSubmitOrder() { alert(`采购订单已创建（草稿），供应商：${newOrderForm.value.supplier}`); showOrderModal.value = false; }
function handleSubmitUpload() { alert("报价单解析任务已推送至MQ，后台异步处理"); showUploadModal.value = false; }
function handleAddSupplier() { alert(`供应商 ${newSupplierForm.value.name} 已添加`); showSupplierModal.value = false; }
function handleSendCompare() { alert("比价任务已发送至MQ"); }
function handleClearanceSuggestion(batch) {
  if (batch.days_to_expiry <= 0) return "立即下架，联系物流安排退回或销毁";
  if (batch.days_to_expiry <= 30) return "大幅降价促销（5-6折），捆绑销售";
  if (batch.days_to_expiry <= 60) return "适度降价（7-8折），加入满减活动";
  return "加入促销专区，搭配热销品组合销售";
}

// 优先级/状态标签映射
const priorityLabels = { urgent: "紧急", high: "高", normal: "普通" };
const priorityColors = { urgent: "#c45757", high: "#d9a86c", normal: "#14786c" };
const statusLabels = { pending: "待处理", approved: "已批准", rejected: "已拒绝", ordered: "已下单", completed: "已完成", draft: "草稿", in_progress: "进行中", cancelled: "已取消" };
const statusColors = { pending: "#999", approved: "#14786c", rejected: "#c45757", ordered: "#2563eb", completed: "#14786c", draft: "#999", in_progress: "#d9a86c", cancelled: "#999" };
</script>

<template>
  <div class="procurement-page">
    <!-- Tab 导航 -->
    <div class="tabs">
      <button v-for="tab in tabs" :key="tab.key" class="tab-button" :class="{ active: activeTab === tab.key }" @click="activeTab = tab.key">
        {{ tab.label }}
      </button>
    </div>

    <!-- ═══ Tab 1: 库存管理 ═══ -->
    <section v-if="activeTab === 'inventory'" class="panel">
      <div class="panel-head">
        <div>
          <h3>库存实时查询</h3>
          <p class="section-note">仅查询无写入，数据来源于ERP库存同步</p>
        </div>
        <div class="panel-actions">
          <button class="ghost-button" @click="showUploadModal = true">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
            上传报价单
          </button>
          <button class="ghost-button" @click="handleSendCompare">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
            发送比价任务
          </button>
        </div>
      </div>

      <div class="filter-bar inventory-filter">
        <input v-model="skuFilter" class="input" placeholder="搜索 SKU / 商品名称" />
        <select v-model="categoryFilter" class="input"><option value="">全部类目</option><option v-for="c in categories" :key="c" :value="c">{{ c }}</option></select>
        <select v-model="warehouseFilter" class="input"><option value="">全部仓库</option><option v-for="w in warehouses" :key="w" :value="w">{{ w }}</option></select>
        <button class="primary-button" @click="handleSearch">查询</button>
        <button class="ghost-button" @click="handleExport">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          导出报表
        </button>
      </div>

      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>SKU</th><th>商品名称</th><th>分类</th><th>现有库存</th><th>在途采购量</th><th>安全库存</th><th>缺口采购量</th><th>仓库</th><th>单位成本</th></tr></thead>
          <tbody>
            <tr v-for="item in filteredInventory" :key="item.sku" :class="{ 'row-warning': getGap(item) > 0 }">
              <td><code>{{ item.sku }}</code></td>
              <td>{{ item.name }}</td>
              <td><span class="tag">{{ item.category }}</span></td>
              <td :class="{ 'cell-danger': item.current_stock < item.safety_stock }">{{ item.current_stock }}</td>
              <td>{{ item.in_transit }}</td>
              <td>{{ item.safety_stock }}</td>
              <td><strong v-if="getGap(item) > 0" class="text-danger">{{ getGap(item) }}</strong><span v-else class="text-ok">0</span></td>
              <td>{{ item.warehouse }}</td>
              <td>¥{{ item.unit_cost.toFixed(2) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="table-footer"><span>共 {{ filteredInventory.length }} 条记录</span></div>
    </section>

    <!-- ═══ Tab 2: 补货建议 ═══ -->
    <section v-if="activeTab === 'suggestions'" class="panel">
      <div class="panel-head">
        <div><h3>补货建议</h3><p class="section-note">系统基于库存与安全库存对比自动生成</p></div>
        <div class="panel-actions">
          <button class="primary-button" @click="handleGenerateSuggestions">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg>
            一键生成补货建议
          </button>
        </div>
      </div>

      <div class="filter-bar suggestion-filter">
        <select v-model="suggestionStatusFilter" class="input"><option value="">全部状态</option><option value="pending">待处理</option><option value="approved">已批准</option><option value="rejected">已拒绝</option><option value="ordered">已下单</option><option value="completed">已完成</option></select>
      </div>

      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>建议ID</th><th>SKU</th><th>商品名称</th><th>当前库存</th><th>安全库存</th><th>建议采购量</th><th>优先级</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="s in filteredSuggestions" :key="s.suggestion_id">
              <td><code>{{ s.suggestion_id }}</code></td>
              <td>{{ s.sku }}</td>
              <td>{{ s.sku_name }}</td>
              <td>{{ s.current_stock }}</td>
              <td>{{ s.safety_stock }}</td>
              <td><strong>{{ s.suggested_quantity }}</strong></td>
              <td><span class="badge" :style="{ background: priorityColors[s.priority] }">{{ priorityLabels[s.priority] }}</span></td>
              <td><span class="badge-outline" :style="{ color: statusColors[s.status], borderColor: statusColors[s.status] }">{{ statusLabels[s.status] }}</span></td>
              <td class="cell-time">{{ s.created_at }}</td>
              <td class="cell-actions">
                <button v-if="s.status === 'pending'" class="btn-sm btn-approve" @click="handleApprove(s.suggestion_id)">批准</button>
                <button v-if="s.status === 'pending'" class="btn-sm btn-reject" @click="handleReject(s.suggestion_id)">拒绝</button>
                <span v-else class="text-muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- ═══ Tab 3: 采购订单 ═══ -->
    <section v-if="activeTab === 'orders'" class="panel">
      <div class="panel-head">
        <div><h3>采购订单</h3><p class="section-note">管理采购订单全生命周期</p></div>
        <button class="primary-button" @click="showOrderModal = true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          创建采购订单
        </button>
      </div>

      <div class="filter-bar suggestion-filter">
        <select v-model="orderStatusFilter" class="input"><option value="">全部状态</option><option value="draft">草稿</option><option value="approved">已审批</option><option value="in_progress">进行中</option><option value="completed">已完成</option></select>
      </div>

      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>订单号</th><th>供应商</th><th>商品明细</th><th>总金额</th><th>状态</th><th>创建人</th><th>创建时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="o in filteredOrders" :key="o.order_id">
              <td><code>{{ o.order_id }}</code></td>
              <td>{{ o.supplier }}</td>
              <td><span v-for="it in o.items" :key="it.sku" class="item-chip">{{ it.name }} × {{ it.quantity }}</span></td>
              <td><strong>¥{{ o.total_amount.toLocaleString() }}</strong></td>
              <td><span class="badge-outline" :style="{ color: statusColors[o.status], borderColor: statusColors[o.status] }">{{ statusLabels[o.status] }}</span></td>
              <td>{{ o.created_by }}</td>
              <td class="cell-time">{{ o.created_at }}</td>
              <td class="cell-actions">
                <button v-if="o.status === 'approved'" class="btn-sm btn-approve" @click="o.status = 'in_progress'">开始执行</button>
                <button v-if="o.status === 'in_progress'" class="btn-sm btn-approve" @click="o.status = 'completed'">完成</button>
                <button v-if="o.status !== 'completed' && o.status !== 'cancelled'" class="btn-sm btn-reject" @click="o.status = 'cancelled'">取消</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- ═══ Tab 4: 供应商管理 ═══ -->
    <section v-if="activeTab === 'suppliers'" class="panel">
      <div class="panel-head">
        <div><h3>供应商管理</h3><p class="section-note">维护供应商档案、评估与比价</p></div>
        <button class="primary-button" @click="showSupplierModal = true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          新增供应商
        </button>
      </div>

      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>供应商ID</th><th>名称</th><th>联系人</th><th>经营品类</th><th>综合评分</th><th>平均交期</th><th>准时率</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="sup in suppliersData" :key="sup.supplier_id">
              <td><code>{{ sup.supplier_id }}</code></td>
              <td><strong>{{ sup.name }}</strong></td>
              <td>{{ sup.contact }}</td>
              <td><span v-for="cat in sup.categories" :key="cat" class="tag">{{ cat }}</span></td>
              <td>
                <div class="score-bar"><div class="score-fill" :style="{ width: sup.overall_score + '%' }"></div></div>
                <span class="score-text">{{ sup.overall_score }}</span>
              </td>
              <td>{{ sup.lead_time_days }} 天</td>
              <td :class="{ 'text-danger': sup.on_time_rate < 80 }">{{ sup.on_time_rate }}%</td>
              <td><span class="badge" style="background:#14786c">活跃</span></td>
              <td class="cell-actions">
                <button class="btn-sm btn-info" @click="alert('评估报告：质量40% + 交期35% + 价格25%')">评估</button>
                <button class="btn-sm btn-info" @click="handleSendCompare">比价</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- ═══ Tab 5: 批次效期 ═══ -->
    <section v-if="activeTab === 'batches'" class="panel">
      <div class="panel-head">
        <div><h3>批次效期管理</h3><p class="section-note">监控商品保质期状态，及时预警和处理</p></div>
        <div class="panel-actions">
          <span class="warning-count" v-if="expiringBatches.length">{{ expiringBatches.length }} 条预警</span>
        </div>
      </div>

      <div class="expiry-summary">
        <div class="summary-card summary-danger"><strong>{{ batchesData.filter(b => b.status === 'expired').length }}</strong><span>已过期</span></div>
        <div class="summary-card summary-warning"><strong>{{ batchesData.filter(b => b.status === 'expiring_soon').length }}</strong><span>临期(≤90天)</span></div>
        <div class="summary-card summary-ok"><strong>{{ batchesData.filter(b => b.status === 'normal').length }}</strong><span>正常</span></div>
      </div>

      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>批次号</th><th>SKU</th><th>商品名称</th><th>数量</th><th>生产日期</th><th>有效期</th><th>剩余天数</th><th>状态</th><th>清仓建议</th></tr></thead>
          <tbody>
            <tr v-for="b in batchesData" :key="b.batch_id" :class="{ 'row-expired': b.status === 'expired', 'row-expiring': b.status === 'expiring_soon' }">
              <td><code>{{ b.batch_id }}</code></td>
              <td>{{ b.sku }}</td>
              <td>{{ b.sku_name }}</td>
              <td>{{ b.quantity }}</td>
              <td>{{ b.production_date }}</td>
              <td>{{ b.expiry_date }}</td>
              <td :class="{ 'text-danger': b.days_to_expiry <= 30, 'text-warning': b.days_to_expiry > 30 && b.days_to_expiry <= 90 }">{{ b.days_to_expiry }} 天</td>
              <td>
                <span v-if="b.status === 'expired'" class="badge" style="background:#c45757">已过期</span>
                <span v-else-if="b.status === 'expiring_soon'" class="badge" style="background:#d9a86c">临期</span>
                <span v-else class="badge" style="background:#14786c">正常</span>
              </td>
              <td class="cell-suggestion">{{ b.status !== 'normal' ? handleClearanceSuggestion(b) : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- ═══ Tab 6: 成本分析 ═══ -->
    <section v-if="activeTab === 'cost'" class="panel">
      <div class="panel-head">
        <div><h3>成本分析</h3><p class="section-note">采购价格趋势、波动分析与优化建议</p></div>
      </div>

      <div class="cost-controls">
        <label>选择 SKU：</label>
        <select v-model="costSku" class="input" style="width:260px">
          <option v-for="item in inventoryData" :key="item.sku" :value="item.sku">{{ item.sku }} - {{ item.name }}</option>
        </select>
      </div>

      <div class="cost-sections">
        <div class="cost-card">
          <h4>成本趋势</h4>
          <div class="trend-badge" :class="costTrendData.trend">{{ costTrendData.trend === 'rising' ? '上涨' : costTrendData.trend === 'falling' ? '下降' : '平稳' }} {{ costTrendData.change_rate }}</div>
          <table class="table mini-table">
            <thead><tr><th>月份</th><th>采购单价</th></tr></thead>
            <tbody><tr v-for="dp in costTrendData.data_points" :key="dp.month"><td>{{ dp.month }}</td><td>¥{{ dp.price.toFixed(2) }}</td></tr></tbody>
          </table>
          <p class="cost-summary">最新价格 <strong>¥{{ costTrendData.latest_price }}</strong>，均价 <strong>¥{{ costTrendData.avg_price }}</strong></p>
        </div>

        <div class="cost-card">
          <h4>价格波动</h4>
          <div class="volatility-grid">
            <div><span>最低价</span><strong>¥{{ costVolatility.min.toFixed(2) }}</strong></div>
            <div><span>最高价</span><strong>¥{{ costVolatility.max.toFixed(2) }}</strong></div>
            <div><span>平均价</span><strong>¥{{ costVolatility.avg.toFixed(2) }}</strong></div>
            <div><span>波动率</span><strong :class="{ 'text-warning': costVolatility.level === 'medium' }">{{ (costVolatility.volatility * 100).toFixed(1) }}%</strong></div>
          </div>
          <p class="cost-summary">波动等级：<strong>{{ costVolatility.level === 'low' ? '低' : costVolatility.level === 'medium' ? '中' : '高' }}</strong></p>
        </div>

        <div class="cost-card">
          <h4>优化建议</h4>
          <div v-for="(opt, idx) in costOptimizations" :key="idx" class="opt-item">
            <span class="opt-type">{{ opt.type }}</span>
            <p>{{ opt.suggestion }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 弹窗：上传报价单 ═══ -->
    <Teleport to="body">
      <div v-if="showUploadModal" class="modal-overlay" @click.self="showUploadModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>上传供应商报价单</h3>
            <button class="modal-close" @click="showUploadModal = false"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
          </div>
          <div class="modal-body">
            <label class="form-field"><span>选择报价文件</span><input type="file" accept=".pdf,.xlsx,.csv" /></label>
            <p class="modal-desc" style="margin-top:12px">支持 PDF、Excel、CSV 格式，系统将自动解析供应商报价信息。</p>
            <p class="modal-hint">仅推送MQ任务，后台异步入库</p>
          </div>
          <div class="modal-footer">
            <button class="ghost-button" @click="showUploadModal = false">取消</button>
            <button class="primary-button" @click="handleSubmitUpload">提交解析任务</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 弹窗：一键生成补货建议（可编辑+审批）═══ -->
    <Teleport to="body">
      <div v-if="showGenerateModal" class="modal-overlay" @click.self="showGenerateModal = false">
        <div class="modal-box modal-box-wide">
          <div class="modal-header">
            <h3>AI 补货建议生成结果</h3>
            <button class="modal-close" @click="showGenerateModal = false"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
          </div>
          <div class="modal-body">
            <p class="modal-desc">系统已根据当前库存与安全库存对比生成以下补货建议。您可以修改采购量后，勾选需要的项目，点击「审批通过」加入建议列表。</p>
            <div v-if="generatedSuggestions.length === 0" class="empty-state">所有SKU库存充足，无需补货</div>
            <table v-else class="table generate-table">
              <thead>
                <tr>
                  <th style="width:40px"><input type="checkbox" @change="$event => generatedSuggestions.forEach(s => s.checked = $event.target.checked)" checked /></th>
                  <th>SKU</th>
                  <th>商品名称</th>
                  <th>现有库存</th>
                  <th>在途</th>
                  <th>安全库存</th>
                  <th>建议采购量</th>
                  <th>优先级</th>
                  <th>原因</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in generatedSuggestions" :key="s.temp_id" :class="{ 'row-unchecked': !s.checked }">
                  <td><input type="checkbox" v-model="s.checked" /></td>
                  <td><code>{{ s.sku }}</code></td>
                  <td>{{ s.sku_name }}</td>
                  <td>{{ s.current_stock }}</td>
                  <td>{{ s.in_transit }}</td>
                  <td>{{ s.safety_stock }}</td>
                  <td><input v-model.number="s.suggested_quantity" type="number" class="input qty-input" min="0" step="50" /></td>
                  <td><span class="badge" :style="{ background: priorityColors[s.priority] }">{{ priorityLabels[s.priority] }}</span></td>
                  <td class="cell-reason">{{ s.reason }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="modal-footer">
            <span class="generate-summary" v-if="generatedSuggestions.length">已选 <strong>{{ generatedSuggestions.filter(s => s.checked).length }}</strong> / {{ generatedSuggestions.length }} 条，总采购量 <strong>{{ generatedSuggestions.filter(s => s.checked).reduce((sum, s) => sum + (s.suggested_quantity || 0), 0) }}</strong> 件</span>
            <button class="ghost-button" @click="showGenerateModal = false">取消</button>
            <button class="primary-button" :disabled="!generatedSuggestions.some(s => s.checked)" @click="handleApproveGenerated">审批通过并加入列表</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 弹窗：AI采购助手已移至智能问答页 ═══ -->

    <!-- ═══ 弹窗：创建采购订单 ═══ -->
    <Teleport to="body">
      <div v-if="showOrderModal" class="modal-overlay" @click.self="showOrderModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>创建采购订单</h3>
            <button class="modal-close" @click="showOrderModal = false"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
          </div>
          <div class="modal-body">
            <div class="form-grid">
              <label class="form-field"><span>供应商</span><select v-model="newOrderForm.supplier" class="input"><option value="" disabled>请选择</option><option v-for="sup in suppliersData" :key="sup.supplier_id" :value="sup.name">{{ sup.name }}</option></select></label>
              <label class="form-field"><span>商品 SKU</span><select v-model="newOrderForm.items_sku" class="input"><option value="" disabled>请选择</option><option v-for="item in inventoryData" :key="item.sku" :value="item.sku">{{ item.sku }} - {{ item.name }}</option></select></label>
              <label class="form-field"><span>采购数量</span><input v-model.number="newOrderForm.items_qty" type="number" class="input" min="1" /></label>
              <label class="form-field"><span>单价 (¥)</span><input v-model.number="newOrderForm.items_price" type="number" class="input" min="0" step="0.01" /></label>
              <label class="form-field"><span>备注</span><input v-model="newOrderForm.remark" class="input" placeholder="可选" /></label>
            </div>
            <div v-if="newOrderForm.items_qty && newOrderForm.items_price" class="order-total">预估总金额：<strong>¥{{ (newOrderForm.items_qty * newOrderForm.items_price).toLocaleString() }}</strong></div>
          </div>
          <div class="modal-footer">
            <button class="ghost-button" @click="showOrderModal = false">取消</button>
            <button class="primary-button" :disabled="!newOrderForm.supplier || !newOrderForm.items_sku" @click="handleSubmitOrder">创建订单（草稿）</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 弹窗：新增供应商 ═══ -->
    <Teleport to="body">
      <div v-if="showSupplierModal" class="modal-overlay" @click.self="showSupplierModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>新增供应商</h3>
            <button class="modal-close" @click="showSupplierModal = false"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
          </div>
          <div class="modal-body">
            <div class="form-grid">
              <label class="form-field"><span>供应商名称</span><input v-model="newSupplierForm.name" class="input" placeholder="请输入" /></label>
              <label class="form-field"><span>联系人</span><input v-model="newSupplierForm.contact" class="input" placeholder="请输入" /></label>
              <label class="form-field"><span>电话</span><input v-model="newSupplierForm.phone" class="input" placeholder="请输入" /></label>
              <label class="form-field"><span>邮箱</span><input v-model="newSupplierForm.email" class="input" placeholder="请输入" /></label>
              <label class="form-field"><span>经营品类（逗号分隔）</span><input v-model="newSupplierForm.categories" class="input" placeholder="护肤品, 面膜" /></label>
              <label class="form-field"><span>平均交期（天）</span><input v-model.number="newSupplierForm.lead_time_days" type="number" class="input" min="1" /></label>
            </div>
          </div>
          <div class="modal-footer">
            <button class="ghost-button" @click="showSupplierModal = false">取消</button>
            <button class="primary-button" :disabled="!newSupplierForm.name" @click="handleAddSupplier">添加供应商</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.procurement-page { display: flex; flex-direction: column; gap: 16px; }
.inventory-filter { grid-template-columns: 1.5fr 1fr 1fr auto auto; }
.suggestion-filter { grid-template-columns: 200px; }
.panel-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.panel-actions .ghost-button { display: flex; align-items: center; gap: 6px; }

.row-warning { background: rgba(217, 168, 108, 0.06); }
.row-expired { background: rgba(196, 87, 87, 0.06); }
.row-expiring { background: rgba(217, 168, 108, 0.08); }
.cell-danger { color: #c45757; font-weight: 600; }
.cell-time { color: #999; font-size: 12px; white-space: nowrap; }
.cell-actions { display: flex; gap: 6px; white-space: nowrap; }
.cell-suggestion { max-width: 220px; font-size: 12px; color: #666; line-height: 1.5; }
.text-danger { color: #c45757; }
.text-warning { color: #d9a86c; }
.text-ok { color: #999; }
.text-muted { color: #ccc; }

.tag { display: inline-block; padding: 2px 8px; border-radius: 6px; background: rgba(20,120,108,0.08); color: #14786c; font-size: 11px; margin-right: 4px; }
.badge { display: inline-block; padding: 3px 10px; border-radius: 10px; color: #fff; font-size: 11px; font-weight: 600; }
.badge-outline { display: inline-block; padding: 3px 10px; border-radius: 10px; border: 1px solid; font-size: 11px; font-weight: 600; }
.item-chip { display: inline-block; padding: 2px 8px; border-radius: 6px; background: #f5f5f5; font-size: 12px; margin-right: 4px; }

.btn-sm { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; transition: opacity 160ms; }
.btn-sm:hover { opacity: 0.85; }
.btn-approve { background: #14786c; color: #fff; }
.btn-reject { background: rgba(196,87,87,0.1); color: #c45757; }
.btn-info { background: rgba(37,99,235,0.1); color: #2563eb; }

.table-footer { padding: 10px 0; font-size: 12px; color: #999; }

.score-bar { width: 60px; height: 6px; border-radius: 3px; background: #eee; display: inline-block; vertical-align: middle; margin-right: 6px; }
.score-fill { height: 100%; border-radius: 3px; background: linear-gradient(135deg, #17a698, #11756a); }
.score-text { font-size: 13px; font-weight: 600; }

.warning-count { display: inline-flex; align-items: center; padding: 4px 12px; border-radius: 8px; background: rgba(196,87,87,0.1); color: #c45757; font-size: 13px; font-weight: 600; }

.expiry-summary { display: flex; gap: 16px; margin-bottom: 16px; }
.summary-card { padding: 14px 20px; border-radius: 12px; text-align: center; min-width: 100px; }
.summary-card strong { display: block; font-size: 28px; margin-bottom: 4px; }
.summary-card span { font-size: 12px; color: #666; }
.summary-danger { background: rgba(196,87,87,0.08); }
.summary-danger strong { color: #c45757; }
.summary-warning { background: rgba(217,168,108,0.12); }
.summary-warning strong { color: #d9a86c; }
.summary-ok { background: rgba(20,120,108,0.08); }
.summary-ok strong { color: #14786c; }

.cost-controls { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; }
.cost-controls label { font-size: 13px; color: #666; white-space: nowrap; }
.cost-sections { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.cost-card { padding: 20px; border-radius: 14px; background: rgba(255,255,255,0.7); border: 1px solid rgba(0,0,0,0.06); }
.cost-card h4 { margin: 0 0 12px; font-size: 15px; }
.cost-card:last-child { grid-column: 1 / -1; }
.trend-badge { display: inline-block; padding: 4px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; margin-bottom: 12px; }
.trend-badge.rising { background: rgba(196,87,87,0.1); color: #c45757; }
.trend-badge.falling { background: rgba(20,120,108,0.1); color: #14786c; }
.trend-badge.stable { background: rgba(153,153,153,0.1); color: #666; }
.mini-table { font-size: 12px; }
.mini-table td { padding: 6px 8px; }
.cost-summary { margin-top: 10px; font-size: 13px; color: #666; }
.volatility-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 8px; }
.volatility-grid div { padding: 10px; border-radius: 8px; background: rgba(255,255,255,0.8); }
.volatility-grid span { display: block; font-size: 11px; color: #999; margin-bottom: 4px; }
.volatility-grid strong { font-size: 18px; }
.opt-item { padding: 10px 14px; border-radius: 10px; background: rgba(255,255,255,0.8); margin-bottom: 8px; }
.opt-type { display: inline-block; padding: 2px 8px; border-radius: 6px; background: rgba(37,99,235,0.1); color: #2563eb; font-size: 11px; font-weight: 600; margin-bottom: 4px; }
.opt-item p { margin: 4px 0 0; font-size: 13px; color: #333; line-height: 1.5; }

.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.form-grid .form-field:last-child:nth-child(odd) { grid-column: 1 / -1; }
.order-total { margin-top: 14px; padding: 12px 16px; border-radius: 10px; background: rgba(20,120,108,0.06); font-size: 14px; text-align: center; }
.order-total strong { color: #14786c; font-size: 18px; }
.modal-hint { font-size: 12px; color: #999; margin-top: 8px; }
.ai-quick-questions { display: flex; flex-wrap: wrap; gap: 8px; }

.modal-box-wide { width: min(800px, 95%); }
.generate-table { font-size: 12px; }
.generate-table td { vertical-align: middle; }
.generate-table input[type="checkbox"] { width: 16px; height: 16px; cursor: pointer; }
.qty-input { width: 90px !important; padding: 6px 8px !important; text-align: center; }
.row-unchecked { opacity: 0.4; }
.cell-reason { max-width: 200px; white-space: normal; font-size: 11px; color: #666; line-height: 1.4; }
.generate-summary { margin-right: auto; font-size: 13px; color: #666; }
.generate-summary strong { color: #14786c; }

@media (max-width: 1200px) {
  .inventory-filter { grid-template-columns: 1fr 1fr; }
  .cost-sections { grid-template-columns: 1fr; }
  .form-grid { grid-template-columns: 1fr; }
}
</style>
