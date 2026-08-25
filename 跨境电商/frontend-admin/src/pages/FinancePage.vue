<script setup>
import { ref, computed, onMounted } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("overview");

// ── n8n 财务复核工作流 ──
const n8nOnline = ref(false);
const n8nIframeSrc = ref("");
const n8nWorkflowId = ref("");
const n8nUrl = ref("http://localhost:5678");

async function checkN8n() {
  try {
    const res = await fetch("/gateway/n8n-status");
    const json = await res.json();
    n8nOnline.value = json.data?.online || false;
    n8nUrl.value = json.data?.n8n_url || "http://localhost:5678";
    n8nWorkflowId.value = json.data?.workflow_id || "";
    if (n8nOnline.value) {
      await loginN8n();
      n8nIframeSrc.value = `/gateway/n8n-proxy/workflow/${n8nWorkflowId.value}`;
    }
  } catch { n8nOnline.value = false; }
}

async function loginN8n() {
  try {
    await fetch("/gateway/n8n-login", { method: "POST" });
  } catch (e) { console.warn("[n8n] 登录失败:", e); }
}

function openN8nFinance() {
  window.open(`${n8nUrl.value}/workflow/${n8nWorkflowId.value}`, "_blank");
}

// ── 采购财务工作流数据 ──
const financeInbox = ref([]);
const financePayments = ref([]);
const financeLedger = ref([]);
const procLoading = ref(false);

async function loadProcFinance() {
  procLoading.value = true;
  try {
    const [inboxRes, payRes, ledgerRes] = await Promise.all([
      fetch("/api/v1/finance/inbox?limit=50"),
      fetch("/api/v1/finance/payments?limit=50"),
      fetch("/api/v1/finance/ledger?limit=100")
    ]);
    const inboxJson = await inboxRes.json();
    const payJson = await payRes.json();
    const ledgerJson = await ledgerRes.json();
    financeInbox.value = inboxJson.data || [];
    financePayments.value = payJson.data || [];
    financeLedger.value = ledgerJson.data || [];
  } catch (e) { console.error("加载财务数据失败", e); }
  procLoading.value = false;
}

onMounted(() => { loadProcFinance(); checkN8n(); });

function inboxStatus(s) {
  const map = { received: "待审核", reviewing: "复核中", paid: "已拨款", archived: "已归档", rejected: "已驳回" };
  return map[s] || s;
}
function inboxStatusColor(s) {
  const map = { received: "#d97706", reviewing: "#2563eb", paid: "#16a34a", archived: "#6b7280", rejected: "#dc2626" };
  return map[s] || "#999";
}

// ── 财务指标 ──
const financeMetrics = [
  { label: "本月营收", value: "¥428K", change: "+8.2%", tone: "teal" },
  { label: "净利润", value: "¥91.2K", change: "+12.5%", tone: "teal" },
  { label: "广告费", value: "¥78.5K", change: "+3.1%", tone: "amber" },
  { label: "物流费", value: "¥46.3K", change: "-2.8%", tone: "teal" },
  { label: "退款损失", value: "¥12.1K", change: "+5.4%", tone: "amber" },
  { label: "毛利率", value: "43.2%", change: "+1.5%", tone: "teal" }
];

// ── 费用结构 ──
const expenseBreakdown = [
  { category: "采购成本", amount: 182400, percent: 42.6, color: "#3b82f6" },
  { category: "广告费用", amount: 78500, percent: 18.3, color: "#f59e0b" },
  { category: "物流费用", amount: 46300, percent: 10.8, color: "#8b5cf6" },
  { category: "平台佣金", amount: 34200, percent: 8.0, color: "#ec4899" },
  { category: "仓储费用", amount: 18600, percent: 4.3, color: "#14b8a6" },
  { category: "退款损失", amount: 12100, percent: 2.8, color: "#ef4444" },
  { category: "其他费用", amount: 55900, percent: 13.1, color: "#999" }
];

// ── 月度结算报表 ──
const settlements = ref([
  { period: "2026-06", sales: 428000, adCost: 78500, logistics: 46300, commission: 34200, warehouse: 18600, refund: 12100, netProfit: 91200, status: "已结算" },
  { period: "2026-05", sales: 397400, adCost: 72000, logistics: 44800, commission: 31800, warehouse: 17200, refund: 11400, netProfit: 81300, status: "已结算" },
  { period: "2026-04", sales: 365000, adCost: 68500, logistics: 42100, commission: 29200, warehouse: 16800, refund: 15800, netProfit: 68900, status: "已结算" },
  { period: "2026-03", sales: 412000, adCost: 75000, logistics: 45600, commission: 33000, warehouse: 17500, refund: 13200, netProfit: 85700, status: "已结算" },
  { period: "2026-02", sales: 358000, adCost: 65000, logistics: 40200, commission: 28600, warehouse: 15900, refund: 10800, netProfit: 72500, status: "已结算" },
  { period: "2026-01", sales: 342000, adCost: 62000, logistics: 38500, commission: 27400, warehouse: 15200, refund: 14600, netProfit: 64300, status: "已结算" }
]);

// ── 对账差异 ──
const reconciliations = ref([
  { id: "REC-001", date: "2026-07-01", platform: "主站商城", erpAmount: 42800, settlementAmount: 42650, diff: -150, status: "待核实", status_color: "#d9a86c" },
  { id: "REC-002", date: "2026-06-28", platform: "主站商城", erpAmount: 35600, settlementAmount: 35600, diff: 0, status: "已确认", status_color: "#14786c" },
  { id: "REC-003", date: "2026-06-25", platform: "主站商城", erpAmount: 28900, settlementAmount: 28750, diff: -150, status: "已确认", status_color: "#14786c" },
  { id: "REC-004", date: "2026-06-22", platform: "主站商城", erpAmount: 41200, settlementAmount: 40800, diff: -400, status: "异常", status_color: "#c45757" }
]);

function formatMoney(val) {
  return val >= 1000 ? (val / 1000).toFixed(1) + "K" : val.toString();
}

// ── 利润趋势 ──
const profitTrend = settlements.value.slice().reverse();
const maxSales = Math.max(...profitTrend.map(s => s.sales));
</script>

<template>
  <div class="finance-page">
    <div class="tab-bar">
      <button class="tab-btn" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <SvgIcon name="chart" size="16" /> 财务概览
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'settlement' }" @click="activeTab = 'settlement'">
        <SvgIcon name="fileText" size="16" /> 结算报表
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'reconciliation' }" @click="activeTab = 'reconciliation'">
        <SvgIcon name="checkCircle" size="16" /> 对账管理
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'procurement' }" @click="activeTab = 'procurement'; loadProcFinance()">
        📦 采购台账
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'workflow' }" @click="activeTab = 'workflow'">
        ⚙️ 审批工作流
      </button>
    </div>

    <!-- ═══ 财务概览 ═══ -->
    <section v-if="activeTab === 'overview'" class="tab-content">
      <div class="metrics-grid">
        <div v-for="m in financeMetrics" :key="m.label" class="metric-card" :class="'tone-' + m.tone">
          <span class="metric-value">{{ m.value }}</span>
          <span class="metric-label">{{ m.label }}</span>
          <span class="metric-change" :class="m.change.startsWith('+') ? 'up' : 'down'">{{ m.change }}</span>
        </div>
      </div>

      <div class="two-col">
        <!-- 费用结构 -->
        <div class="panel">
          <h3><SvgIcon name="operations" size="16" color="#3b82f6" /> 费用结构</h3>
          <div class="expense-list">
            <div v-for="e in expenseBreakdown" :key="e.category" class="expense-item">
              <div class="expense-info">
                <span class="expense-cat">{{ e.category }}</span>
                <span class="expense-amt">¥{{ formatMoney(e.amount) }}</span>
              </div>
              <div class="expense-bar-wrap">
                <div class="expense-bar" :style="{ width: e.percent + '%', background: e.color }" />
              </div>
              <span class="expense-pct">{{ e.percent }}%</span>
            </div>
          </div>
        </div>

        <!-- 利润趋势 -->
        <div class="panel">
          <h3><SvgIcon name="trendUp" size="16" color="#14786c" /> 月度利润趋势</h3>
          <div class="trend-chart">
            <div v-for="s in profitTrend" :key="s.period" class="trend-bar-group">
              <div class="trend-bars">
                <div class="trend-bar bar-sales" :style="{ height: (s.sales / maxSales * 100) + '%' }" :title="'营收 ¥' + formatMoney(s.sales)" />
                <div class="trend-bar bar-profit" :style="{ height: (s.netProfit / maxSales * 100) + '%' }" :title="'利润 ¥' + formatMoney(s.netProfit)" />
              </div>
              <span class="trend-label">{{ s.period.slice(5) }}月</span>
            </div>
          </div>
          <div class="trend-legend">
            <span class="legend-item"><span class="legend-dot dot-sales" /> 营收</span>
            <span class="legend-item"><span class="legend-dot dot-profit" /> 利润</span>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 结算报表 ═══ -->
    <section v-if="activeTab === 'settlement'" class="tab-content">
      <div class="panel">
        <h3>月度结算明细</h3>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>月份</th><th>销售额</th><th>广告费</th><th>物流费</th><th>佣金</th><th>仓储</th><th>退款</th><th>净利润</th><th>状态</th></tr>
            </thead>
            <tbody>
              <tr v-for="s in settlements" :key="s.period">
                <td><strong>{{ s.period }}</strong></td>
                <td>¥{{ formatMoney(s.sales) }}</td>
                <td class="text-expense">¥{{ formatMoney(s.adCost) }}</td>
                <td class="text-expense">¥{{ formatMoney(s.logistics) }}</td>
                <td class="text-expense">¥{{ formatMoney(s.commission) }}</td>
                <td class="text-expense">¥{{ formatMoney(s.warehouse) }}</td>
                <td class="text-expense">¥{{ formatMoney(s.refund) }}</td>
                <td class="text-profit"><strong>¥{{ formatMoney(s.netProfit) }}</strong></td>
                <td><span class="status-settled">{{ s.status }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 对账管理 ═══ -->
    <section v-if="activeTab === 'reconciliation'" class="tab-content">
      <div class="panel">
        <h3>平台对账差异</h3>
        <p class="panel-desc">ERP系统与平台结算数据的差异比对</p>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>对账单号</th><th>日期</th><th>平台</th><th>ERP金额</th><th>结算金额</th><th>差异</th><th>状态</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in reconciliations" :key="r.id">
                <td><code>{{ r.id }}</code></td>
                <td>{{ r.date }}</td>
                <td>{{ r.platform }}</td>
                <td>¥{{ r.erpAmount.toLocaleString() }}</td>
                <td>¥{{ r.settlementAmount.toLocaleString() }}</td>
                <td :class="r.diff !== 0 ? 'text-danger' : 'text-success'">
                  {{ r.diff !== 0 ? (r.diff > 0 ? '+' : '') + '¥' + r.diff : '—' }}
                </td>
                <td><span class="status-tag" :style="{ color: r.status_color, borderColor: r.status_color }">{{ r.status }}</span></td>
                <td>
                  <button v-if="r.status === '待核实'" class="btn-xs btn-primary" @click="alert('核实：' + r.id)">核实</button>
                  <button class="btn-xs btn-ghost">详情</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 审批工作流 ═══ -->
    <section v-if="activeTab === 'workflow'" class="tab-content">
      <div class="wf-header">
        <div class="wf-status" :class="{ online: n8nOnline }">
          <span class="wf-dot"></span>
          <span>财务复核工作流引擎：{{ n8nOnline ? '运行中' : '离线' }}</span>
        </div>
        <button v-if="n8nOnline" class="btn-xs btn-primary" @click="openN8nFinance">↗️ 新窗口打开</button>
      </div>
      <div v-if="!n8nOnline" class="wf-offline">
        <p>⚠️ n8n 工作流引擎未启动，请确保 n8n 服务运行在端口 5678</p>
      </div>
      <div v-else class="wf-iframe-wrap">
        <div class="wf-iframe-header">
          <span class="wf-iframe-title">📐 财务复核工作流编辑器</span>
          <button class="btn-xs btn-primary" @click="openN8nFinance">↗️ 新窗口打开</button>
        </div>
        <iframe
          v-if="n8nIframeSrc"
          :src="n8nIframeSrc"
          class="wf-iframe"
          frameborder="0"
          allow="clipboard-read; clipboard-write"
        />
        <div v-else class="wf-loading">⏳ 正在加载工作流编辑器...</div>
      </div>
    </section>

    <!-- ═══ 采购台账 ═══ -->
    <section v-if="activeTab === 'procurement'" class="tab-content">
      <!-- n8n 工作流状态 -->
      <div class="n8n-status-bar" :class="{ online: n8nOnline }">
        <span class="n8n-dot"></span>
        <span>n8n 财务工作流：{{ n8nOnline ? '运行中' : '离线' }}</span>
        <button class="btn-xs btn-primary" @click="openN8nFinance">⚙️ 打开 n8n 编辑器</button>
      </div>

      <div class="proc-metrics">
        <div class="proc-metric-card">
          <div class="proc-metric-value">{{ financeInbox.length }}</div>
          <div class="proc-metric-label">收件箱总数</div>
        </div>
        <div class="proc-metric-card">
          <div class="proc-metric-value">{{ financeInbox.filter(i => i.status === 'received' || i.status === 'reviewing').length }}</div>
          <div class="proc-metric-label">待处理</div>
        </div>
        <div class="proc-metric-card">
          <div class="proc-metric-value">{{ financePayments.length }}</div>
          <div class="proc-metric-label">已拨款</div>
        </div>
        <div class="proc-metric-card">
          <div class="proc-metric-value">¥{{ financePayments.reduce((s, p) => s + (p.amount || 0), 0).toLocaleString() }}</div>
          <div class="proc-metric-label">拨款总额</div>
        </div>
        <div class="proc-metric-card">
          <div class="proc-metric-value">{{ financeLedger.length }}</div>
          <div class="proc-metric-label">记账凭证</div>
        </div>
      </div>

      <!-- 收件箱台账 -->
      <div class="panel">
        <h3>📦 采购收件箱台账</h3>
        <p class="panel-desc">采购审核通过后自动推送至财务系统的全量数据记录</p>
        <div v-if="procLoading" class="loading">加载中...</div>
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>审核单号</th><th>审批人</th><th>商品数</th><th>总数量</th><th>总金额</th><th>预算校验</th><th>采购单号</th><th>状态</th><th>接收时间</th></tr>
            </thead>
            <tbody>
              <tr v-for="item in financeInbox" :key="item.review_id">
                <td><code>{{ item.review_id }}</code></td>
                <td>{{ item.approver }}</td>
                <td>{{ item.item_count }}</td>
                <td>{{ item.total_qty }}</td>
                <td class="text-profit"><strong>¥{{ (item.total_cost || 0).toLocaleString() }}</strong></td>
                <td>
                  <span :class="item.budget_check_passed ? 'text-success' : 'text-danger'">
                    {{ item.budget_check_passed ? '✅ 通过' : '❌ 超标' }}
                  </span>
                </td>
                <td>{{ item.purchase_order_id || '—' }}</td>
                <td>
                  <span class="status-tag" :style="{ color: inboxStatusColor(item.status), borderColor: inboxStatusColor(item.status) }">
                    {{ inboxStatus(item.status) }}
                  </span>
                </td>
                <td class="cell-time">{{ item.received_at ? item.received_at.replace('T',' ').slice(0,16) : '—' }}</td>
              </tr>
              <tr v-if="financeInbox.length === 0">
                <td colspan="9" class="empty-row">暂无采购收件记录</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 拨款记录 -->
      <div class="panel">
        <h3>💰 拨款记录</h3>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>拨款单号</th><th>审核单号</th><th>金额</th><th>支付方式</th><th>状态</th><th>审批人</th><th>拨款时间</th></tr>
            </thead>
            <tbody>
              <tr v-for="p in financePayments" :key="p.payment_id">
                <td><code>{{ p.payment_id }}</code></td>
                <td><code>{{ p.review_id }}</code></td>
                <td class="text-profit"><strong>¥{{ (p.amount || 0).toLocaleString() }}</strong></td>
                <td>{{ p.payment_method === 'bank_transfer' ? '银行转账' : p.payment_method }}</td>
                <td><span class="status-settled">{{ p.status === 'paid' ? '已拨款' : p.status }}</span></td>
                <td>{{ p.note || '—' }}</td>
                <td class="cell-time">{{ p.paid_at ? p.paid_at.replace('T',' ').slice(0,16) : '—' }}</td>
              </tr>
              <tr v-if="financePayments.length === 0">
                <td colspan="7" class="empty-row">暂无拨款记录</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 记账凭证 -->
      <div class="panel">
        <h3>📒 记账凭证（借贷双录）</h3>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>凭证号</th><th>审核单号</th><th>方向</th><th>科目</th><th>金额</th><th>摘要</th><th>创建时间</th></tr>
            </thead>
            <tbody>
              <tr v-for="l in financeLedger" :key="l.id">
                <td><code>{{ l.voucher_no }}</code></td>
                <td><code>{{ l.review_id }}</code></td>
                <td :class="l.direction === 'debit' ? 'text-profit' : 'text-expense'">
                  {{ l.direction === 'debit' ? '借方' : '贷方' }}
                </td>
                <td>{{ l.account }}</td>
                <td><strong>¥{{ (l.amount || 0).toLocaleString() }}</strong></td>
                <td>{{ l.description }}</td>
                <td class="cell-time">{{ l.created_at ? l.created_at.replace('T',' ').slice(0,16) : '—' }}</td>
              </tr>
              <tr v-if="financeLedger.length === 0">
                <td colspan="7" class="empty-row">暂无记账凭证</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

  </div>
</template>

<style scoped>
.finance-page { display: flex; flex-direction: column; gap: 16px; padding-bottom: 20px; }

.tab-bar { display: flex; gap: 6px; }
.tab-btn { padding: 9px 18px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.7); cursor: pointer; font-size: 13px; display: flex; align-items: center; gap: 6px; transition: 160ms; }
.tab-btn.active { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; border-color: transparent; }
.tab-btn.active svg { stroke: #fff; }
.tab-content { display: flex; flex-direction: column; gap: 16px; }

.metrics-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.metric-card { padding: 16px; border-radius: 12px; background: rgba(255,255,255,0.85); border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 2px; }
.tone-teal { border-left-color: #14786c; }
.tone-amber { border-left-color: #d9a86c; }
.metric-value { font-size: 22px; font-weight: 700; color: var(--text-strong); }
.metric-label { font-size: 12px; color: #888; }
.metric-change { font-size: 11px; font-weight: 600; }
.metric-change.up { color: #14786c; }
.metric-change.down { color: #c45757; }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.panel { padding: 20px; border-radius: 14px; background: rgba(255,255,255,0.85); }
.panel h3 { margin: 0 0 14px; font-size: 15px; display: flex; align-items: center; gap: 8px; }
.panel-desc { font-size: 13px; color: #888; margin: -4px 0 14px; }

/* 费用结构 */
.expense-list { display: flex; flex-direction: column; gap: 10px; }
.expense-item { display: grid; grid-template-columns: 120px 1fr 40px; align-items: center; gap: 8px; }
.expense-info { display: flex; justify-content: space-between; }
.expense-cat { font-size: 12px; }
.expense-amt { font-size: 12px; color: #888; }
.expense-bar-wrap { height: 8px; background: #f0f0f0; border-radius: 4px; overflow: hidden; }
.expense-bar { height: 100%; border-radius: 4px; transition: width 300ms; }
.expense-pct { font-size: 11px; color: #999; text-align: right; }

/* 利润趋势图 */
.trend-chart { display: flex; align-items: flex-end; gap: 12px; height: 160px; padding: 10px 0; }
.trend-bar-group { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; }
.trend-bars { display: flex; gap: 3px; align-items: flex-end; flex: 1; width: 100%; }
.trend-bar { width: 50%; border-radius: 4px 4px 0 0; min-height: 4px; transition: height 300ms; }
.bar-sales { background: linear-gradient(to top, #3b82f6, #60a5fa); }
.bar-profit { background: linear-gradient(to top, #14786c, #17a698); }
.trend-label { font-size: 11px; color: #999; }
.trend-legend { display: flex; gap: 16px; margin-top: 8px; }
.legend-item { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #888; }
.legend-dot { width: 10px; height: 10px; border-radius: 3px; }
.dot-sales { background: #3b82f6; }
.dot-profit { background: #14786c; }

.text-expense { color: #c45757; }
.text-profit { color: #14786c; }
.text-danger { color: #c45757; font-weight: 600; }
.text-success { color: #14786c; font-weight: 600; }
.status-settled { font-size: 12px; color: #14786c; font-weight: 600; padding: 3px 8px; border-radius: 6px; background: rgba(20,120,108,0.08); }
.status-tag { display: inline-block; padding: 3px 10px; border-radius: 8px; border: 1px solid; font-size: 11px; font-weight: 600; }

.btn-xs { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; margin-right: 4px; }
.btn-primary { background: rgba(20,120,108,0.12); color: #14786c; font-weight: 600; }
.btn-ghost { background: rgba(37,99,235,0.06); color: #2563eb; }

@media (max-width: 768px) {
  .metrics-grid { grid-template-columns: repeat(3, 1fr); }
  .two-col { grid-template-columns: 1fr; }
}

/* 采购台账 */
.n8n-status-bar { display: flex; align-items: center; gap: 8px; padding: 10px 16px; border-radius: 10px; background: #fef2f2; border: 1px solid #fecaca; font-size: 13px; }
.n8n-status-bar.online { background: #f0fdf4; border-color: #bbf7d0; }
.n8n-dot { width: 8px; height: 8px; border-radius: 50%; background: #dc2626; }
.n8n-status-bar.online .n8n-dot { background: #16a34a; }
.proc-metrics { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
.proc-metric-card { padding: 14px; border-radius: 12px; background: rgba(255,255,255,0.9); border-left: 4px solid #14786c; display: flex; flex-direction: column; gap: 2px; }
.proc-metric-value { font-size: 20px; font-weight: 700; color: #1e293b; }
.proc-metric-label { font-size: 12px; color: #888; }
.cell-time { font-size: 11px; color: #94a3b8; }
.empty-row { text-align: center; color: #94a3b8; padding: 20px 0; font-style: italic; }
.loading { text-align: center; padding: 30px; color: #94a3b8; }

/* 审批工作流 */
.wf-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.wf-status { display: flex; align-items: center; gap: 8px; padding: 10px 16px; border-radius: 10px; background: #fef2f2; border: 1px solid #fecaca; font-size: 13px; }
.wf-status.online { background: #f0fdf4; border-color: #bbf7d0; }
.wf-dot { width: 8px; height: 8px; border-radius: 50%; background: #dc2626; }
.wf-status.online .wf-dot { background: #16a34a; box-shadow: 0 0 6px rgba(22,163,74,0.4); }
.wf-offline { padding: 24px; border-radius: 10px; background: #fffbeb; border: 1px solid #fde68a; text-align: center; }
.wf-offline p { color: #92400e; font-size: 14px; margin: 0; }
.wf-iframe-wrap { background: #fff; border: 1px solid #e8e8ec; border-radius: 10px; overflow: hidden; margin-top: 8px; }
.wf-iframe-header { display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; background: #f8fafc; border-bottom: 1px solid #e8e8ec; }
.wf-iframe-title { font-size: 13px; font-weight: 600; color: #1e293b; }
.wf-iframe { width: 100%; height: calc(100vh - 280px); min-height: 560px; max-height: 780px; border: none; display: block; }
.wf-loading { display: flex; align-items: center; justify-content: center; height: 200px; color: #94a3b8; font-size: 14px; }
</style>
