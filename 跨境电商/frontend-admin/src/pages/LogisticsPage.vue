<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("overview");
const statusFilter = ref("");

// ── 物流指标 ──
const logisticsMetrics = [
  { label: "总订单", value: "156", note: "本月", tone: "teal" },
  { label: "运输中", value: "23", note: "平均2.3天", tone: "amber" },
  { label: "已送达", value: "128", note: "82%准时率", tone: "teal" },
  { label: "异常订单", value: "5", note: "需处理", tone: "amber" }
];

// ── 订单列表 ──
const orders = ref([
  { id: "ORD-240701-001", tracking: "SF1234567890", customer: "王小姐", address: "北京市朝阳区", carrier: "顺丰速运", status: "运输中", status_color: "#2563eb", estimated: "07-04", updated: "07-02 08:30", items: "积雪草爽肤水×2" },
  { id: "ORD-240701-002", tracking: "YT9876543210", customer: "张先生", address: "上海市浦东新区", carrier: "圆通速递", status: "已送达", status_color: "#14786c", estimated: "07-03", updated: "07-03 14:20", items: "维C亮白面膜×3" },
  { id: "ORD-240630-003", tracking: "ZT5678901234", customer: "李女士", address: "广州市天河区", carrier: "中通快递", status: "异常", status_color: "#c45757", estimated: "07-02", updated: "07-02 10:15", items: "哑光口红+护手霜", exception: "地址不详，需联系客户" },
  { id: "ORD-240630-004", tracking: "JD2345678901", customer: "赵先生", address: "深圳市南山区", carrier: "京东物流", status: "已送达", status_color: "#14786c", estimated: "07-01", updated: "07-01 16:45", items: "SPF50防晒霜×1" },
  { id: "ORD-240629-005", tracking: "SF3456789012", customer: "陈女士", address: "杭州市西湖区", carrier: "顺丰速运", status: "已取消", status_color: "#999", estimated: "-", updated: "06-30 09:00", items: "花香调香水×1" },
  { id: "ORD-240628-006", tracking: "YT4567890123", customer: "周先生", address: "成都市锦江区", carrier: "圆通速递", status: "运输中", status_color: "#2563eb", estimated: "07-05", updated: "07-03 07:00", items: "玻尿酸精华液×2" },
  { id: "ORD-240628-007", tracking: "DB6789012345", customer: "吴女士", address: "武汉市江汉区", carrier: "德邦物流", status: "异常", status_color: "#c45757", estimated: "07-02", updated: "07-01 18:30", items: "A款礼盒套装×1", exception: "包裹破损，需重新发货" }
]);

const filteredOrders = computed(() => {
  if (!statusFilter.value) return orders.value;
  return orders.value.filter(o => o.status === statusFilter.value);
});

// ── 物流异常 ──
const exceptions = computed(() => orders.value.filter(o => o.status === "异常"));

// ── 承运商统计 ──
const carrierStats = [
  { name: "顺丰速运", orders: 52, onTime: "96%", avgDays: "1.8", rating: 4.8 },
  { name: "圆通速递", orders: 38, onTime: "84%", avgDays: "2.5", rating: 4.2 },
  { name: "中通快递", orders: 31, onTime: "87%", avgDays: "2.3", rating: 4.3 },
  { name: "京东物流", orders: 22, onTime: "95%", avgDays: "1.5", rating: 4.9 },
  { name: "德邦物流", orders: 13, onTime: "77%", avgDays: "3.1", rating: 3.8 }
];

function handleResolveException(order) {
  alert(`处理异常：${order.id}\n原因：${order.exception}\n操作：联系承运商确认`);
}

// ── 配送进度追踪弹窗 ──
const showTrackModal = ref(false);
const trackOrder = ref(null);

const trackSteps = [
  { time: "07-01 09:00", desc: "商家已发货", location: "广州仓库" },
  { time: "07-01 14:30", desc: "包裹已揽收", location: "广州转运中心" },
  { time: "07-02 06:15", desc: "包裹运输中", location: "长沙转运中心" },
  { time: "07-02 18:00", desc: "包裹到达目的地", location: "北京转运中心" },
  { time: "07-03 09:30", desc: "快递员派送中", location: "北京市朝阳区" }
];

function openTrackModal(order) {
  trackOrder.value = order;
  showTrackModal.value = true;
}
</script>

<template>
  <div class="logistics-page">
    <div class="tab-bar">
      <button class="tab-btn" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <SvgIcon name="logistics" size="16" /> 物流概览
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'orders' }" @click="activeTab = 'orders'">
        <SvgIcon name="package" size="16" /> 订单跟踪
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'exceptions' }" @click="activeTab = 'exceptions'">
        <SvgIcon name="alertTriangle" size="16" /> 异常处理
        <span v-if="exceptions.length" class="badge-red">{{ exceptions.length }}</span>
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'carriers' }" @click="activeTab = 'carriers'">
        <SvgIcon name="map" size="16" /> 承运商管理
      </button>
    </div>

    <!-- ═══ 物流概览 ═══ -->
    <section v-if="activeTab === 'overview'" class="tab-content">
      <div class="stats-row">
        <div v-for="m in logisticsMetrics" :key="m.label" class="stat-card" :class="'stat-' + m.tone">
          <span class="stat-value">{{ m.value }}</span>
          <span class="stat-label">{{ m.label }}</span>
          <span class="stat-note">{{ m.note }}</span>
        </div>
      </div>
      <div class="two-col">
        <div class="panel">
          <h3><SvgIcon name="alertTriangle" size="16" color="#c45757" /> 待处理异常</h3>
          <div v-if="exceptions.length === 0" class="empty-state">暂无异常</div>
          <div v-for="e in exceptions" :key="e.id" class="exception-card">
            <div class="exc-header">
              <code>{{ e.id }}</code>
              <span class="exc-carrier">{{ e.carrier }}</span>
            </div>
            <p class="exc-reason">{{ e.exception }}</p>
            <div class="exc-footer">
              <span>{{ e.customer }} · {{ e.address }}</span>
              <button class="btn-xs btn-danger" @click="handleResolveException(e)">处理</button>
            </div>
          </div>
        </div>
        <div class="panel">
          <h3><SvgIcon name="trendUp" size="16" color="#14786c" /> 配送状态分布</h3>
          <div class="status-dist">
            <div v-for="o in orders" :key="o.id" class="dist-item">
              <span class="dist-id">{{ o.tracking.slice(-6) }}</span>
              <div class="dist-bar-wrap">
                <div class="dist-bar" :style="{ background: o.status_color, width: o.status === '已送达' ? '100%' : o.status === '运输中' ? '60%' : o.status === '异常' ? '80%' : '30%' }" />
              </div>
              <span class="dist-status" :style="{ color: o.status_color }">{{ o.status }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 订单跟踪 ═══ -->
    <section v-if="activeTab === 'orders'" class="tab-content">
      <div class="panel">
        <div class="panel-header">
          <h3>订单物流跟踪</h3>
          <div class="filter-row">
            <select v-model="statusFilter" class="filter-select">
              <option value="">全部状态</option>
              <option>运输中</option><option>已送达</option><option>异常</option><option>已取消</option>
            </select>
          </div>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>订单号</th><th>运单号</th><th>客户</th><th>承运商</th><th>商品</th><th>状态</th><th>预计到达</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="o in filteredOrders" :key="o.id">
                <td><code>{{ o.id }}</code></td>
                <td class="cell-mono">{{ o.tracking }}</td>
                <td>{{ o.customer }}</td>
                <td>{{ o.carrier }}</td>
                <td class="cell-desc">{{ o.items }}</td>
                <td><span class="status-tag" :style="{ color: o.status_color, borderColor: o.status_color }">{{ o.status }}</span></td>
                <td class="cell-muted">{{ o.estimated }}</td>
                <td>
                  <button class="btn-xs btn-ghost" @click="openTrackModal(o)">
                    <SvgIcon name="map" size="12" color="#2563eb" /> 追踪
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 异常处理 ═══ -->
    <section v-if="activeTab === 'exceptions'" class="tab-content">
      <div class="panel">
        <h3>物流异常工单</h3>
        <div v-if="exceptions.length === 0" class="empty-state">
          <SvgIcon name="checkCircle" size="40" color="#14786c" />
          <p>所有订单物流正常，暂无异常</p>
        </div>
        <div v-for="e in exceptions" :key="e.id" class="exception-full">
          <div class="exc-full-header">
            <div>
              <code>{{ e.id }}</code>
              <span class="exc-badge" :style="{ background: e.status_color }">{{ e.status }}</span>
            </div>
            <span class="exc-time">{{ e.updated }}</span>
          </div>
          <div class="exc-full-body">
            <div class="exc-detail-grid">
              <div><label>运单号</label><span>{{ e.tracking }}</span></div>
              <div><label>承运商</label><span>{{ e.carrier }}</span></div>
              <div><label>客户</label><span>{{ e.customer }}</span></div>
              <div><label>地址</label><span>{{ e.address }}</span></div>
              <div><label>商品</label><span>{{ e.items }}</span></div>
            </div>
            <div class="exc-reason-box">
              <label>异常原因</label>
              <p>{{ e.exception }}</p>
            </div>
          </div>
          <div class="exc-full-actions">
            <button class="btn-xs btn-primary" @click="handleResolveException(e)">处理异常</button>
            <button class="btn-xs btn-ghost">通知客户</button>
            <button class="btn-xs btn-ghost">联系承运商</button>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 承运商管理 ═══ -->
    <section v-if="activeTab === 'carriers'" class="tab-content">
      <div class="panel">
        <h3>承运商绩效</h3>
        <p class="panel-desc">各承运商的配送效率和服务质量评估</p>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>承运商</th><th>本月订单</th><th>准时率</th><th>平均时效</th><th>评分</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="c in carrierStats" :key="c.name">
                <td><strong>{{ c.name }}</strong></td>
                <td>{{ c.orders }}</td>
                <td :class="parseInt(c.onTime) >= 90 ? 'text-success' : 'text-warning'">{{ c.onTime }}</td>
                <td>{{ c.avgDays }}天</td>
                <td>{{ c.rating }}/5.0</td>
                <td>
                  <button class="btn-xs btn-ghost">查看报告</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 物流追踪弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="showTrackModal && trackOrder" class="modal-overlay" @click.self="showTrackModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>物流追踪 - {{ trackOrder.tracking }}</h3>
            <button class="modal-close" @click="showTrackModal = false">
              <SvgIcon name="close" size="18" />
            </button>
          </div>
          <div class="modal-body">
            <div class="track-info-row">
              <span><strong>{{ trackOrder.customer }}</strong></span>
              <span>{{ trackOrder.carrier }}</span>
              <span class="status-tag" :style="{ color: trackOrder.status_color, borderColor: trackOrder.status_color }">{{ trackOrder.status }}</span>
            </div>
            <div class="track-timeline">
              <div v-for="(step, i) in trackSteps" :key="i" class="track-step" :class="{ latest: i === trackSteps.length - 1 }">
                <div class="track-dot" />
                <div class="track-content">
                  <strong>{{ step.desc }}</strong>
                  <span>{{ step.location }}</span>
                  <small>{{ step.time }}</small>
                </div>
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="secondary-button" @click="showTrackModal = false">关闭</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.logistics-page { display: flex; flex-direction: column; gap: 16px; }

.tab-bar { display: flex; gap: 6px; align-items: center; }
.tab-btn { padding: 9px 18px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.7); cursor: pointer; font-size: 13px; display: flex; align-items: center; gap: 6px; transition: 160ms; }
.tab-btn.active { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; border-color: transparent; }
.tab-btn.active svg { stroke: #fff; }
.badge-red { background: #c45757; color: #fff; font-size: 10px; padding: 1px 6px; border-radius: 8px; font-weight: 700; }
.tab-content { display: flex; flex-direction: column; gap: 16px; }

.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat-card { padding: 18px; border-radius: 14px; background: rgba(255,255,255,0.85); border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 4px; }
.stat-teal { border-left-color: #14786c; }
.stat-amber { border-left-color: #d9a86c; }
.stat-value { font-size: 26px; font-weight: 700; }
.stat-label { font-size: 12px; color: #888; }
.stat-note { font-size: 11px; color: #aaa; }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.panel { padding: 20px; border-radius: 14px; background: rgba(255,255,255,0.85); }
.panel h3 { margin: 0 0 12px; font-size: 15px; display: flex; align-items: center; gap: 8px; }
.panel-desc { font-size: 13px; color: #888; margin: -4px 0 14px; }
.panel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.filter-select { padding: 7px 12px; border-radius: 8px; border: 1px solid var(--line); font-size: 13px; }
.empty-state { text-align: center; padding: 32px; color: #999; }

.exception-card { padding: 14px; border-radius: 10px; background: rgba(196,87,87,0.04); border: 1px solid rgba(196,87,87,0.1); margin-bottom: 10px; }
.exc-header { display: flex; justify-content: space-between; margin-bottom: 6px; }
.exc-header code { font-size: 12px; }
.exc-carrier { font-size: 12px; color: #888; }
.exc-reason { font-size: 13px; color: #c45757; margin: 0 0 8px; }
.exc-footer { display: flex; justify-content: space-between; align-items: center; }
.exc-footer span { font-size: 12px; color: #999; }

.exception-full { padding: 16px; border-radius: 12px; background: #fff; border: 1px solid rgba(0,0,0,0.06); margin-bottom: 12px; }
.exc-full-header { display: flex; justify-content: space-between; margin-bottom: 10px; }
.exc-full-header code { font-size: 12px; }
.exc-badge { padding: 3px 10px; border-radius: 6px; color: #fff; font-size: 11px; font-weight: 600; margin-left: 8px; }
.exc-time { font-size: 12px; color: #bbb; }
.exc-detail-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin-bottom: 10px; }
.exc-detail-grid label { display: block; font-size: 10px; color: #bbb; }
.exc-detail-grid span { font-size: 13px; }
.exc-reason-box { padding: 10px; border-radius: 8px; background: rgba(196,87,87,0.04); }
.exc-reason-box label { font-size: 11px; color: #c45757; font-weight: 600; }
.exc-reason-box p { margin: 4px 0 0; font-size: 13px; }
.exc-full-actions { display: flex; gap: 8px; margin-top: 10px; }

.status-dist { display: flex; flex-direction: column; gap: 8px; }
.dist-item { display: grid; grid-template-columns: 60px 1fr 60px; align-items: center; gap: 8px; }
.dist-id { font-family: monospace; font-size: 11px; color: #999; }
.dist-bar-wrap { height: 6px; background: #f0f0f0; border-radius: 3px; overflow: hidden; }
.dist-bar { height: 100%; border-radius: 3px; transition: width 300ms; }
.dist-status { font-size: 11px; font-weight: 600; text-align: right; }

.status-tag { display: inline-block; padding: 3px 10px; border-radius: 8px; border: 1px solid; font-size: 11px; font-weight: 600; }
.cell-mono { font-family: monospace; font-size: 12px; }
.cell-muted { color: #999; font-size: 12px; }
.cell-desc { max-width: 150px; font-size: 12px; }
.text-success { color: #14786c; font-weight: 600; }
.text-warning { color: #d9a86c; font-weight: 600; }

.btn-xs { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; margin-right: 4px; }
.btn-primary { background: rgba(20,120,108,0.12); color: #14786c; font-weight: 600; }
.btn-ghost { background: rgba(37,99,235,0.06); color: #2563eb; display: inline-flex; align-items: center; gap: 4px; }
.btn-danger { background: rgba(196,87,87,0.1); color: #c45757; font-weight: 600; }

/* 追踪弹窗 */
.track-info-row { display: flex; gap: 12px; align-items: center; margin-bottom: 16px; font-size: 13px; }
.track-timeline { display: flex; flex-direction: column; }
.track-step { display: flex; gap: 14px; padding: 12px 0; position: relative; }
.track-step:not(:last-child)::before { content: ''; position: absolute; left: 7px; top: 28px; bottom: -12px; width: 2px; background: #e5e7eb; }
.track-step.latest .track-dot { background: #14786c; box-shadow: 0 0 0 4px rgba(20,120,108,0.2); }
.track-dot { width: 16px; height: 16px; border-radius: 50%; background: #ddd; margin-top: 2px; flex-shrink: 0; }
.track-content strong { display: block; font-size: 13px; }
.track-content span { font-size: 12px; color: #888; }
.track-content small { font-size: 11px; color: #bbb; }

@media (max-width: 768px) {
  .stats-row { grid-template-columns: repeat(2, 1fr); }
  .two-col { grid-template-columns: 1fr; }
  .exc-detail-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
