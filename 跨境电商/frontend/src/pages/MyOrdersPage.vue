<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("all");
const tabs = [
  { key: "all", label: "全部订单" },
  { key: "pending", label: "待付款" },
  { key: "shipping", label: "待发货" },
  { key: "delivering", label: "待收货" },
  { key: "done", label: "已完成" }
];

const orders = ref([
  {
    id: "ORD-20260710-001", status: "待发货", statusKey: "shipping", statusColor: "#d9a86c",
    created: "2026-07-10 14:30", payMethod: "微信支付",
    items: [
      { name: "积雪草舒缓爽肤水 150ml", qty: 2, price: 89 },
      { name: "玻尿酸精华液 30ml", qty: 1, price: 128 }
    ],
    total: 306, tracking: ""
  },
  {
    id: "ORD-20260708-002", status: "待收货", statusKey: "delivering", statusColor: "#2563eb",
    created: "2026-07-08 09:15", payMethod: "支付宝",
    items: [
      { name: "维C亮白面膜 5片装", qty: 3, price: 59 }
    ],
    total: 177, tracking: "SF1234567890"
  },
  {
    id: "ORD-20260705-003", status: "已完成", statusKey: "done", statusColor: "#14786c",
    created: "2026-07-05 16:45", payMethod: "微信支付",
    items: [
      { name: "哑光口红 #01 正红色", qty: 1, price: 79 },
      { name: "玫瑰护手霜 75ml", qty: 2, price: 39 }
    ],
    total: 157, tracking: ""
  },
  {
    id: "ORD-20260701-004", status: "已完成", statusKey: "done", statusColor: "#14786c",
    created: "2026-07-01 20:10", payMethod: "支付宝",
    items: [
      { name: "SPF50防晒霜 60ml", qty: 1, price: 109 }
    ],
    total: 109, tracking: ""
  },
  {
    id: "ORD-20260628-005", status: "已完成", statusKey: "done", statusColor: "#14786c",
    created: "2026-06-28 11:30", payMethod: "微信支付",
    items: [
      { name: "花香调香水 50ml", qty: 1, price: 268 }
    ],
    total: 268, tracking: ""
  }
]);

const filteredOrders = computed(() => {
  if (activeTab.value === "all") return orders.value;
  return orders.value.filter(o => o.statusKey === activeTab.value);
});

// 物流追踪弹窗
const showTrack = ref(false);
const trackOrder = ref(null);
const trackSteps = [
  { time: "07-08 09:00", desc: "商家已发货", loc: "广州仓库", done: true },
  { time: "07-08 14:30", desc: "包裹已揽收", loc: "广州转运中心", done: true },
  { time: "07-09 06:15", desc: "包裹运输中", loc: "长沙转运中心", done: true },
  { time: "07-09 18:00", desc: "到达目的地", loc: "北京转运中心", done: true },
  { time: "07-10 09:30", desc: "快递员派送中", loc: "北京市朝阳区", done: false }
];

function openTrack(order) {
  trackOrder.value = order;
  showTrack.value = true;
}
</script>

<template>
  <div class="orders-page">
    <div class="page-title">
      <SvgIcon name="clipboard" size="22" color="#14786c" />
      <h2>我的订单</h2>
    </div>

    <!-- 状态Tab -->
    <div class="order-tabs">
      <button
        v-for="tab in tabs" :key="tab.key"
        class="order-tab" :class="{ active: activeTab === tab.key }"
        @click="activeTab = tab.key"
      >{{ tab.label }}</button>
    </div>

    <!-- 订单列表 -->
    <div class="order-list">
      <div v-for="order in filteredOrders" :key="order.id" class="order-card">
        <div class="order-card-header">
          <div class="order-meta">
            <code>{{ order.id }}</code>
            <span class="order-date">{{ order.created }}</span>
            <span class="pay-method">{{ order.payMethod }}</span>
          </div>
          <span class="order-status" :style="{ color: order.statusColor }">{{ order.status }}</span>
        </div>

        <div class="order-items">
          <div v-for="(item, i) in order.items" :key="i" class="order-item-row">
            <div class="item-info">
              <SvgIcon name="package" size="16" color="#999" />
              <span>{{ item.name }}</span>
            </div>
            <span class="item-qty">×{{ item.qty }}</span>
            <span class="item-price">¥{{ item.price }}</span>
          </div>
        </div>

        <div class="order-card-footer">
          <span class="order-total">共{{ order.items.reduce((s,i) => s+i.qty, 0) }}件 合计：<strong>¥{{ order.total }}</strong></span>
          <div class="order-actions">
            <button v-if="order.statusKey === 'delivering'" class="action-btn primary" @click="openTrack(order)">
              <SvgIcon name="truck" size="13" /> 查看物流
            </button>
            <button v-if="order.statusKey === 'done'" class="action-btn ghost" @click="alert('评价：' + order.id)">
              <SvgIcon name="star" size="13" /> 评价
            </button>
            <button v-if="order.statusKey === 'shipping'" class="action-btn danger" @click="alert('取消：' + order.id)">取消订单</button>
            <button class="action-btn ghost" @click="alert('详情：' + order.id)">订单详情</button>
          </div>
        </div>
      </div>

      <div v-if="filteredOrders.length === 0" class="empty-state">
        <SvgIcon name="clipboard" size="40" color="#ddd" />
        <p>暂无相关订单</p>
      </div>
    </div>

    <!-- 物流追踪弹窗 -->
    <Teleport to="body">
      <div v-if="showTrack && trackOrder" class="modal-overlay" @click.self="showTrack = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>物流追踪</h3>
            <button class="modal-close" @click="showTrack = false">
              <SvgIcon name="close" size="18" />
            </button>
          </div>
          <div class="modal-body">
            <div class="track-order-info">
              <code>{{ trackOrder.id }}</code>
              <span>{{ trackOrder.tracking }}</span>
            </div>
            <div class="track-timeline">
              <div v-for="(step, i) in trackSteps" :key="i" class="track-step" :class="{ latest: i === trackSteps.length - 1, done: step.done }">
                <div class="track-dot" />
                <div class="track-content">
                  <strong>{{ step.desc }}</strong>
                  <span>{{ step.loc }}</span>
                  <small>{{ step.time }}</small>
                </div>
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="secondary-button" @click="showTrack = false">关闭</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.orders-page { display: flex; flex-direction: column; gap: 16px; }
.page-title { display: flex; align-items: center; gap: 8px; }
.page-title h2 { margin: 0; font-size: 20px; }

.order-tabs { display: flex; gap: 4px; background: #fff; padding: 6px; border-radius: 12px; }
.order-tab { padding: 8px 18px; border-radius: 8px; border: none; background: transparent; cursor: pointer; font-size: 13px; color: #666; transition: 160ms; }
.order-tab:hover { background: #f5f5f5; }
.order-tab.active { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; font-weight: 600; }

.order-list { display: flex; flex-direction: column; gap: 12px; }
.order-card { background: #fff; border-radius: 14px; overflow: hidden; }

.order-card-header { display: flex; justify-content: space-between; align-items: center; padding: 14px 16px; border-bottom: 1px solid #f5f5f5; }
.order-meta { display: flex; align-items: center; gap: 12px; }
.order-meta code { font-size: 12px; color: #666; background: #f5f5f5; padding: 2px 8px; border-radius: 4px; }
.order-date { font-size: 12px; color: #999; }
.pay-method { font-size: 12px; color: #999; background: #f8f8f8; padding: 2px 8px; border-radius: 4px; }
.order-status { font-size: 13px; font-weight: 600; }

.order-items { padding: 12px 16px; }
.order-item-row { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid #fafafa; }
.order-item-row:last-child { border-bottom: none; }
.item-info { flex: 1; display: flex; align-items: center; gap: 8px; font-size: 13px; }
.item-qty { font-size: 12px; color: #999; min-width: 40px; text-align: center; }
.item-price { font-size: 13px; font-weight: 600; color: #333; min-width: 60px; text-align: right; }

.order-card-footer { display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; border-top: 1px solid #f5f5f5; background: #fafbfc; }
.order-total { font-size: 13px; color: #666; }
.order-total strong { font-size: 16px; color: #c45757; }
.order-actions { display: flex; gap: 8px; }
.action-btn { padding: 6px 14px; border-radius: 8px; border: 1px solid #eee; background: #fff; cursor: pointer; font-size: 12px; display: flex; align-items: center; gap: 4px; transition: 160ms; color: #666; }
.action-btn:hover { border-color: #ddd; }
.action-btn.primary { background: rgba(20,120,108,0.08); color: #14786c; border-color: rgba(20,120,108,0.2); font-weight: 600; }
.action-btn.ghost { background: rgba(37,99,235,0.04); color: #2563eb; border-color: rgba(37,99,235,0.15); }
.action-btn.danger { color: #c45757; border-color: rgba(196,87,87,0.2); }

.empty-state { text-align: center; padding: 60px 0; background: #fff; border-radius: 14px; }
.empty-state p { color: #999; margin-top: 12px; }

/* Track timeline */
.track-order-info { display: flex; gap: 12px; align-items: center; margin-bottom: 16px; font-size: 13px; }
.track-order-info code { background: #f5f5f5; padding: 2px 8px; border-radius: 4px; }
.track-timeline { display: flex; flex-direction: column; }
.track-step { display: flex; gap: 14px; padding: 12px 0; position: relative; }
.track-step:not(:last-child)::before { content: ''; position: absolute; left: 7px; top: 28px; bottom: -12px; width: 2px; background: #e5e7eb; }
.track-step.done:not(:last-child)::before { background: #14786c; }
.track-dot { width: 16px; height: 16px; border-radius: 50%; background: #ddd; margin-top: 2px; flex-shrink: 0; }
.track-step.done .track-dot { background: #14786c; }
.track-step.latest .track-dot { background: #14786c; box-shadow: 0 0 0 4px rgba(20,120,108,0.2); }
.track-content strong { display: block; font-size: 13px; }
.track-content span { font-size: 12px; color: #888; }
.track-content small { font-size: 11px; color: #bbb; }
</style>
