<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("overview");

// ── 店铺数据 ──
const storeStats = [
  { label: "今日订单", value: "12", note: "待发货3单", tone: "amber" },
  { label: "本月销售额", value: "¥38K", note: "环比+15%", tone: "teal" },
  { label: "在售商品", value: "28", note: "5个库存预警", tone: "amber" },
  { label: "客户满意度", value: "4.8", note: "5分制", tone: "teal" }
];

// ── 商品上架工单状态 ──
const workflowItems = ref([
  { id: "APP-001", name: "玫瑰精油面膜 10片装", status: "待采购拍照", status_color: "#d9a86c" },
  { id: "APP-002", name: "视黄醇夜间精华 30ml", status: "待运营编写", status_color: "#2563eb" },
  { id: "APP-003", name: "玻尿酸保湿面霜 50g", status: "待商家审核", status_color: "#a855f7" },
  { id: "APP-004", name: "绿茶控油洁面乳", status: "已上架", status_color: "#14786c" }
]);

// ── 近期订单 ──
const recentOrders = ref([
  { id: "ORD_20260701_001", customer: "王小姐", items: "积雪草爽肤水×2", total: 178, status: "待发货", status_color: "#d9a86c", date: "07-01 14:30" },
  { id: "ORD_20260701_002", customer: "张先生", items: "维C亮白面膜×3", total: 177, status: "已发货", status_color: "#2563eb", date: "07-01 10:15" },
  { id: "ORD_20260630_003", customer: "李女士", items: "哑光口红+护手霜", total: 157, status: "已完成", status_color: "#14786c", date: "06-30 16:45" },
  { id: "ORD_20260630_004", customer: "赵先生", items: "SPF50防晒霜×1", total: 109, status: "已完成", status_color: "#14786c", date: "06-30 09:20" },
  { id: "ORD_20260629_005", customer: "陈女士", items: "花香调香水×1", total: 268, status: "已取消", status_color: "#999", date: "06-29 20:10" }
]);

// ── 商品管理 ──
const products = ref([
  { id: 1, name: "积雪草舒缓爽肤水", category: "护肤品", price: 89, stock: 120, sales: 2340, rating: 4.8, online: true },
  { id: 2, name: "玻尿酸精华液", category: "精华液", price: 128, stock: 850, sales: 1856, rating: 4.9, online: true },
  { id: 3, name: "维C亮白面膜", category: "面膜", price: 59, stock: 200, sales: 5621, rating: 4.7, online: true },
  { id: 4, name: "哑光口红 #01", category: "彩妆", price: 79, stock: 65, sales: 3200, rating: 4.8, online: true },
  { id: 5, name: "SPF50防晒霜", category: "护肤品", price: 109, stock: 1200, sales: 4560, rating: 4.9, online: true },
  { id: 6, name: "花香调香水", category: "香氛", price: 268, stock: 220, sales: 780, rating: 4.5, online: false }
]);

const searchProduct = ref("");
const filteredProducts = computed(() => {
  if (!searchProduct.value) return products.value;
  return products.value.filter(p => p.name.includes(searchProduct.value) || p.category.includes(searchProduct.value));
});

function toggleProductOnline(product) {
  product.online = !product.online;
}

// ── 店铺通知 ──
const notifications = [
  { type: "warning", text: "积雪草爽肤水库存低于100件，建议补货", time: "2小时前" },
  { type: "info", text: "工单APP-003等待您审核运营素材", time: "5小时前" },
  { type: "success", text: "绿茶控油洁面乳已成功上架", time: "1天前" },
  { type: "warning", text: "哑光口红库存仅剩65件，关注补货", time: "1天前" }
];

const notifIcons = { warning: "alertTriangle", info: "bell", success: "checkCircle" };
const notifColors = { warning: "#d9a86c", info: "#2563eb", success: "#14786c" };
</script>

<template>
  <div class="merchant-page">
    <!-- Tab导航 -->
    <div class="tab-bar">
      <button class="tab-btn" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <SvgIcon name="dashboard" size="16" /> 经营概览
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'orders' }" @click="activeTab = 'orders'">
        <SvgIcon name="package" size="16" /> 订单管理
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'products' }" @click="activeTab = 'products'">
        <SvgIcon name="list" size="16" /> 商品管理
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'workflow' }" @click="activeTab = 'workflow'">
        <SvgIcon name="workflow" size="16" /> 上架工单
      </button>
    </div>

    <!-- ═══ 经营概览 ═══ -->
    <section v-if="activeTab === 'overview'" class="tab-content">
      <div class="stats-row">
        <div v-for="s in storeStats" :key="s.label" class="stat-card" :class="'stat-' + s.tone">
          <span class="stat-value">{{ s.value }}</span>
          <span class="stat-label">{{ s.label }}</span>
          <span class="stat-note">{{ s.note }}</span>
        </div>
      </div>

      <div class="two-col">
        <div class="panel">
          <h3><SvgIcon name="bell" size="16" color="#d9a86c" /> 系统通知</h3>
          <div class="notif-list">
            <div v-for="(n, i) in notifications" :key="i" class="notif-item">
              <SvgIcon :name="notifIcons[n.type]" size="18" :color="notifColors[n.type]" />
              <div class="notif-body">
                <p>{{ n.text }}</p>
                <small>{{ n.time }}</small>
              </div>
            </div>
          </div>
        </div>
        <div class="panel">
          <h3><SvgIcon name="workflow" size="16" color="#2563eb" /> 工单进度</h3>
          <div class="wf-mini-list">
            <div v-for="w in workflowItems" :key="w.id" class="wf-mini">
              <span class="wf-id">{{ w.id }}</span>
              <span class="wf-name">{{ w.name }}</span>
              <span class="wf-status" :style="{ color: w.status_color }">{{ w.status }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 订单管理 ═══ -->
    <section v-if="activeTab === 'orders'" class="tab-content">
      <div class="panel">
        <h3>近期订单</h3>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>订单号</th><th>客户</th><th>商品</th><th>金额</th><th>状态</th><th>日期</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="o in recentOrders" :key="o.id">
                <td><code>{{ o.id }}</code></td>
                <td>{{ o.customer }}</td>
                <td>{{ o.items }}</td>
                <td><strong>¥{{ o.total }}</strong></td>
                <td><span class="status-tag" :style="{ color: o.status_color, borderColor: o.status_color }">{{ o.status }}</span></td>
                <td class="cell-muted">{{ o.date }}</td>
                <td>
                  <button v-if="o.status === '待发货'" class="btn-xs btn-primary" @click="alert('发货：' + o.id)">发货</button>
                  <button class="btn-xs btn-ghost" @click="alert('详情：' + o.id)">详情</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 商品管理 ═══ -->
    <section v-if="activeTab === 'products'" class="tab-content">
      <div class="panel">
        <div class="panel-header">
          <h3>在售商品</h3>
          <input v-model="searchProduct" class="search-input" placeholder="搜索商品..." />
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>商品名称</th><th>分类</th><th>售价</th><th>库存</th><th>销量</th><th>评分</th><th>状态</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="p in filteredProducts" :key="p.id">
                <td><strong>{{ p.name }}</strong></td>
                <td>{{ p.category }}</td>
                <td>¥{{ p.price }}</td>
                <td :class="{ 'text-danger': p.stock < 100 }">{{ p.stock }}</td>
                <td>{{ p.sales }}</td>
                <td>{{ p.rating }}</td>
                <td>
                  <button class="toggle-btn" :class="p.online ? 'online' : 'offline'" @click="toggleProductOnline(p)">
                    {{ p.online ? '在售' : '已下架' }}
                  </button>
                </td>
                <td>
                  <button class="btn-xs btn-ghost" @click="alert('编辑：' + p.name)">
                    <SvgIcon name="edit" size="14" color="#2563eb" /> 编辑
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 上架工单 ═══ -->
    <section v-if="activeTab === 'workflow'" class="tab-content">
      <div class="panel">
        <h3>商品上架工单</h3>
        <p class="panel-desc">跟踪商品从申请到上架的全流程状态</p>
        <div class="wf-list-full">
          <div v-for="w in workflowItems" :key="w.id" class="wf-card-full">
            <div class="wf-card-top">
              <span class="wf-id">{{ w.id }}</span>
              <span class="wf-badge" :style="{ background: w.status_color }">{{ w.status }}</span>
            </div>
            <h4>{{ w.name }}</h4>
            <div class="wf-progress-bar">
              <div class="wf-step" :class="{ done: ['待运营编写','待商家审核','待上架','已上架'].includes(w.status) }">
                <SvgIcon name="check" size="14" />
                <span>提交</span>
              </div>
              <div class="wf-step" :class="{ done: ['待商家审核','待上架','已上架'].includes(w.status) }">
                <SvgIcon name="image" size="14" />
                <span>拍照</span>
              </div>
              <div class="wf-step" :class="{ done: ['待上架','已上架'].includes(w.status) }">
                <SvgIcon name="edit" size="14" />
                <span>编写</span>
              </div>
              <div class="wf-step" :class="{ done: ['已上架'].includes(w.status) }">
                <SvgIcon name="checkCircle" size="14" />
                <span>上架</span>
              </div>
            </div>
            <button v-if="w.status === '待商家审核'" class="btn-xs btn-primary" @click="alert('审核：' + w.name)">审核素材</button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.merchant-page { display: flex; flex-direction: column; gap: 16px; }

.tab-bar { display: flex; gap: 6px; }
.tab-btn { padding: 9px 18px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.7); cursor: pointer; font-size: 13px; display: flex; align-items: center; gap: 6px; transition: 160ms; }
.tab-btn.active { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; border-color: transparent; }
.tab-btn.active svg { stroke: #fff; }

.tab-content { display: flex; flex-direction: column; gap: 16px; }

.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat-card { padding: 18px; border-radius: 14px; background: rgba(255,255,255,0.85); border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 4px; }
.stat-teal { border-left-color: #14786c; }
.stat-amber { border-left-color: #d9a86c; }
.stat-value { font-size: 26px; font-weight: 700; color: var(--text-strong); }
.stat-label { font-size: 12px; color: #888; }
.stat-note { font-size: 11px; color: #aaa; }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }

.panel { padding: 20px; border-radius: 14px; background: rgba(255,255,255,0.85); }
.panel h3 { margin: 0 0 12px; font-size: 15px; display: flex; align-items: center; gap: 8px; }
.panel-desc { font-size: 13px; color: #888; margin: -4px 0 14px; }
.panel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.search-input { padding: 7px 12px; border-radius: 8px; border: 1px solid var(--line); font-size: 13px; width: 200px; }

.notif-list { display: flex; flex-direction: column; gap: 10px; }
.notif-item { display: flex; gap: 10px; align-items: flex-start; padding: 8px 0; border-bottom: 1px solid rgba(0,0,0,0.04); }
.notif-body p { margin: 0; font-size: 13px; }
.notif-body small { font-size: 11px; color: #bbb; }

.wf-mini-list { display: flex; flex-direction: column; gap: 8px; }
.wf-mini { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid rgba(0,0,0,0.04); }
.wf-mini .wf-id { font-family: monospace; font-size: 11px; color: #bbb; min-width: 60px; }
.wf-mini .wf-name { flex: 1; font-size: 13px; }
.wf-mini .wf-status { font-size: 12px; font-weight: 600; }

.status-tag { display: inline-block; padding: 3px 10px; border-radius: 8px; border: 1px solid; font-size: 11px; font-weight: 600; }
.cell-muted { color: #999; font-size: 12px; }

.btn-xs { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; margin-right: 4px; }
.btn-primary { background: rgba(20,120,108,0.12); color: #14786c; font-weight: 600; }
.btn-primary:hover { background: rgba(20,120,108,0.2); }
.btn-ghost { background: rgba(37,99,235,0.06); color: #2563eb; display: inline-flex; align-items: center; gap: 4px; }
.btn-ghost:hover { background: rgba(37,99,235,0.12); }

.toggle-btn { padding: 4px 12px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; font-weight: 600; }
.toggle-btn.online { background: rgba(20,120,108,0.1); color: #14786c; }
.toggle-btn.offline { background: rgba(153,153,153,0.1); color: #999; }
.text-danger { color: #c45757; font-weight: 600; }

.wf-list-full { display: flex; flex-direction: column; gap: 12px; }
.wf-card-full { padding: 16px; border-radius: 12px; background: #fff; border: 1px solid rgba(0,0,0,0.06); }
.wf-card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.wf-card-full h4 { margin: 0 0 10px; font-size: 14px; }
.wf-badge { padding: 3px 10px; border-radius: 6px; color: #fff; font-size: 11px; font-weight: 600; }

.wf-progress-bar { display: flex; gap: 0; margin-bottom: 10px; }
.wf-step { flex: 1; display: flex; align-items: center; gap: 4px; font-size: 11px; color: #ccc; padding: 6px 0; border-bottom: 2px solid #eee; }
.wf-step.done { color: #14786c; border-bottom-color: #14786c; }
.wf-step.done svg { stroke: #14786c; }

@media (max-width: 768px) {
  .stats-row { grid-template-columns: repeat(2, 1fr); }
  .two-col { grid-template-columns: 1fr; }
}
</style>
