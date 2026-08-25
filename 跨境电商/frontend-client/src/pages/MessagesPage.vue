<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeCategory = ref("all");
const categories = [
  { key: "all", label: "全部消息", icon: "inbox", count: 12 },
  { key: "system", label: "系统通知", icon: "bell", count: 3 },
  { key: "logistics", label: "物流消息", icon: "truck", count: 5 },
  { key: "promo", label: "优惠活动", icon: "gift", count: 4 }
];

const messages = ref([
  { id: 1, category: "logistics", title: "包裹已发货", content: "您的订单 ORD-20260710-001 已发货，快递单号 SF1234567890，预计3天内到达。", time: "10分钟前", read: false, icon: "truck", iconColor: "#2563eb" },
  { id: 2, category: "system", title: "账户安全提醒", content: "检测到您的账户在新设备登录，如非本人操作请及时修改密码。", time: "1小时前", read: false, icon: "lock", iconColor: "#c45757" },
  { id: 3, category: "promo", title: "夏日清凉特惠", content: "防晒霜系列限时8折，满199再减30！活动截止7月15日。", time: "2小时前", read: false, icon: "tag", iconColor: "#d9a86c" },
  { id: 4, category: "logistics", title: "包裹运输中", content: "您的包裹已到达长沙转运中心，正在加速为您派送。", time: "昨天 18:30", read: true, icon: "truck", iconColor: "#2563eb" },
  { id: 5, category: "system", title: "积分到账通知", content: "您购物获得的89积分已到账，当前可用积分580。", time: "昨天 14:00", read: true, icon: "award", iconColor: "#14786c" },
  { id: 6, category: "promo", title: "会员专属优惠券", content: "尊敬的会员，您有3张新优惠券已到账，满200减30、满100减15。", time: "07-08 09:00", read: true, icon: "gift", iconColor: "#d9a86c" },
  { id: 7, category: "logistics", title: "包裹已签收", content: "您的订单 ORD-20260705-003 已签收，如有问题请在7天内申请售后。", time: "07-07 16:00", read: true, icon: "package", iconColor: "#14786c" },
  { id: 8, category: "system", title: "密码修改成功", content: "您的登录密码已于07-06修改成功，如非本人操作请联系客服。", time: "07-06 11:20", read: true, icon: "lock", iconColor: "#999" },
  { id: 9, category: "promo", title: "新品上市通知", content: "视黄醇夜间精华正式上市！首发限量特惠，前100名赠精美礼盒。", time: "07-05 10:00", read: true, icon: "star", iconColor: "#d9a86c" },
  { id: 10, category: "logistics", title: "快递员派送中", content: "您的包裹正由快递员小王(138****5678)派送中，请保持电话畅通。", time: "07-04 09:30", read: true, icon: "truck", iconColor: "#2563eb" },
  { id: 11, category: "logistics", title: "包裹已揽收", content: "您购买的商品已打包发出，快递公司已揽收。", time: "07-03 14:00", read: true, icon: "package", iconColor: "#14786c" },
  { id: 12, category: "promo", title: "7月会员日活动", content: "每月15日会员日，全场满300减50，积分兑换翻倍！敬请期待。", time: "07-01 08:00", read: true, icon: "gift", iconColor: "#d9a86c" }
]);

const filteredMessages = computed(() => {
  if (activeCategory.value === "all") return messages.value;
  return messages.value.filter(m => m.category === activeCategory.value);
});

const unreadCount = computed(() => messages.value.filter(m => !m.read).length);

function markRead(msg) {
  msg.read = true;
}

function markAllRead() {
  messages.value.forEach(m => m.read = true);
}

function deleteMessage(id) {
  messages.value = messages.value.filter(m => m.id !== id);
}

function getCategoryIcon(cat) {
  return categories.find(c => c.key === cat)?.icon || "inbox";
}
</script>

<template>
  <div class="messages-page">
    <div class="page-header">
      <div class="page-title">
        <SvgIcon name="mail" size="22" color="#14786c" />
        <h2>消息中心</h2>
        <span v-if="unreadCount > 0" class="unread-badge">{{ unreadCount }}条未读</span>
      </div>
      <button class="mark-all-btn" @click="markAllRead">
        <SvgIcon name="check" size="14" /> 全部已读
      </button>
    </div>

    <div class="messages-layout">
      <!-- 左侧分类 -->
      <aside class="msg-sidebar">
        <button
          v-for="cat in categories" :key="cat.key"
          class="msg-cat-btn"
          :class="{ active: activeCategory === cat.key }"
          @click="activeCategory = cat.key"
        >
          <SvgIcon :name="cat.icon" size="16" />
          <span class="cat-label">{{ cat.label }}</span>
          <span class="cat-count">{{ cat.count }}</span>
        </button>
      </aside>

      <!-- 右侧消息列表 -->
      <div class="msg-list">
        <div
          v-for="msg in filteredMessages" :key="msg.id"
          class="msg-card"
          :class="{ unread: !msg.read }"
          @click="markRead(msg)"
        >
          <div class="msg-icon" :style="{ background: msg.iconColor + '15' }">
            <SvgIcon :name="msg.icon" size="18" :color="msg.iconColor" />
          </div>
          <div class="msg-body">
            <div class="msg-title-row">
              <strong>{{ msg.title }}</strong>
              <span v-if="!msg.read" class="unread-dot" />
            </div>
            <p class="msg-content">{{ msg.content }}</p>
            <div class="msg-footer">
              <span class="msg-time">{{ msg.time }}</span>
              <button class="msg-delete" @click.stop="deleteMessage(msg.id)">
                <SvgIcon name="trash" size="13" color="#ccc" />
              </button>
            </div>
          </div>
        </div>

        <div v-if="filteredMessages.length === 0" class="empty-state">
          <SvgIcon name="inbox" size="40" color="#ddd" />
          <p>暂无消息</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.messages-page { display: flex; flex-direction: column; gap: 16px; }

.page-header { display: flex; justify-content: space-between; align-items: center; }
.page-title { display: flex; align-items: center; gap: 8px; }
.page-title h2 { margin: 0; font-size: 20px; }
.unread-badge { font-size: 11px; color: #fff; background: #c45757; padding: 2px 8px; border-radius: 10px; font-weight: 600; }

.mark-all-btn { display: flex; align-items: center; gap: 4px; padding: 7px 14px; border-radius: 8px; border: 1px solid #eee; background: #fff; color: #666; cursor: pointer; font-size: 12px; transition: 160ms; }
.mark-all-btn:hover { border-color: #14786c; color: #14786c; }

.messages-layout { display: grid; grid-template-columns: 200px 1fr; gap: 16px; min-height: 500px; }

/* Sidebar */
.msg-sidebar { display: flex; flex-direction: column; gap: 4px; background: #fff; border-radius: 14px; padding: 8px; height: fit-content; }
.msg-cat-btn { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 8px; border: none; background: transparent; cursor: pointer; font-size: 13px; color: #666; transition: 160ms; text-align: left; }
.msg-cat-btn:hover { background: #f8f9fa; }
.msg-cat-btn.active { background: rgba(20,120,108,0.08); color: #14786c; font-weight: 600; }
.msg-cat-btn.active svg { stroke: #14786c; }
.cat-label { flex: 1; }
.cat-count { font-size: 11px; color: #999; background: #f5f5f5; padding: 1px 7px; border-radius: 10px; }
.msg-cat-btn.active .cat-count { background: rgba(20,120,108,0.12); color: #14786c; }

/* Message list */
.msg-list { display: flex; flex-direction: column; gap: 8px; }
.msg-card { display: flex; gap: 14px; padding: 16px; background: #fff; border-radius: 12px; cursor: pointer; transition: all 160ms; border: 1px solid transparent; }
.msg-card:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.04); }
.msg-card.unread { border-color: rgba(20,120,108,0.15); background: rgba(20,120,108,0.02); }

.msg-icon { width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }

.msg-body { flex: 1; min-width: 0; }
.msg-title-row { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.msg-title-row strong { font-size: 14px; }
.unread-dot { width: 8px; height: 8px; border-radius: 50%; background: #c45757; flex-shrink: 0; }

.msg-content { font-size: 13px; color: #666; line-height: 1.5; margin: 0 0 8px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.msg-footer { display: flex; justify-content: space-between; align-items: center; }
.msg-time { font-size: 11px; color: #bbb; }
.msg-delete { border: none; background: transparent; cursor: pointer; padding: 4px; border-radius: 4px; transition: 160ms; opacity: 0; }
.msg-card:hover .msg-delete { opacity: 1; }
.msg-delete:hover { background: rgba(196,87,87,0.08); }

.empty-state { text-align: center; padding: 60px 0; background: #fff; border-radius: 14px; grid-column: 1 / -1; }
.empty-state p { color: #999; margin-top: 12px; }

@media (max-width: 768px) {
  .messages-layout { grid-template-columns: 1fr; }
  .msg-sidebar { flex-direction: row; overflow-x: auto; }
  .msg-cat-btn { white-space: nowrap; }
}
</style>
