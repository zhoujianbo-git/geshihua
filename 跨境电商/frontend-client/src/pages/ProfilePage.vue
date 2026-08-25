<script setup>
import { ref } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeMenu = ref("info");
const menus = [
  { key: "info", label: "个人信息", icon: "user" },
  { key: "address", label: "收货地址", icon: "location" },
  { key: "coupon", label: "我的优惠券", icon: "tag" },
  { key: "points", label: "我的积分", icon: "award" },
  { key: "security", label: "账户安全", icon: "lock" }
];

// 个人信息
const userInfo = ref({
  name: "林玥", phone: "138****6789", email: "linyue@example.com",
  gender: "女", birthday: "1998-05-12", memberSince: "2025-03"
});

// 收货地址
const addresses = ref([
  { id: 1, name: "林玥", phone: "13812346789", addr: "北京市朝阳区建国路88号SOHO现代城A座1205", default: true },
  { id: 2, name: "林玥", phone: "13812346789", addr: "上海市浦东新区陆家嘴环路1000号恒生银行大厦", default: false }
]);

// 优惠券
const coupons = ref([
  { id: 1, name: "满200减30", min: 200, discount: 30, expire: "2026-07-20", used: false },
  { id: 2, name: "满100减15", min: 100, discount: 15, expire: "2026-07-15", used: false },
  { id: 3, name: "新人专享5折", min: 0, discount: 0, expire: "2026-06-30", used: true }
]);

// 积分
const pointsHistory = [
  { desc: "购物奖励 - 积雪草爽肤水", points: +89, date: "07-10" },
  { desc: "购物奖励 - 维C面膜", points: +59, date: "07-08" },
  { desc: "签到奖励", points: +5, date: "07-07" },
  { desc: "兑换优惠券 -100积分", points: -100, date: "07-05" }
];
const totalPoints = ref(580);
</script>

<template>
  <div class="profile-page">
    <div class="profile-layout">
      <!-- 左侧菜单 -->
      <aside class="profile-sidebar">
        <div class="profile-card">
          <div class="profile-avatar">{{ userInfo.name.charAt(0) }}</div>
          <strong>{{ userInfo.name }}</strong>
          <span class="member-tag">会员</span>
        </div>
        <nav class="profile-menu">
          <button
            v-for="m in menus" :key="m.key"
            class="menu-item" :class="{ active: activeMenu === m.key }"
            @click="activeMenu = m.key"
          >
            <SvgIcon :name="m.icon" size="16" />
            <span>{{ m.label }}</span>
          </button>
        </nav>
      </aside>

      <!-- 右侧内容 -->
      <main class="profile-content">
        <!-- 个人信息 -->
        <section v-if="activeMenu === 'info'" class="content-section">
          <h3>个人信息</h3>
          <div class="info-grid">
            <div class="info-row"><label>昵称</label><span>{{ userInfo.name }}</span></div>
            <div class="info-row"><label>手机号</label><span>{{ userInfo.phone }}</span></div>
            <div class="info-row"><label>邮箱</label><span>{{ userInfo.email }}</span></div>
            <div class="info-row"><label>性别</label><span>{{ userInfo.gender }}</span></div>
            <div class="info-row"><label>生日</label><span>{{ userInfo.birthday }}</span></div>
            <div class="info-row"><label>注册时间</label><span>{{ userInfo.memberSince }}</span></div>
          </div>
          <button class="edit-btn" @click="alert('编辑个人信息')">
            <SvgIcon name="edit" size="14" /> 编辑资料
          </button>
        </section>

        <!-- 收货地址 -->
        <section v-if="activeMenu === 'address'" class="content-section">
          <div class="section-head">
            <h3>收货地址</h3>
            <button class="add-btn" @click="alert('新增地址')">
              <SvgIcon name="plus" size="14" /> 新增地址
            </button>
          </div>
          <div class="address-list">
            <div v-for="a in addresses" :key="a.id" class="address-card">
              <div class="addr-header">
                <strong>{{ a.name }}</strong>
                <span>{{ a.phone }}</span>
                <span v-if="a.default" class="default-tag">默认</span>
              </div>
              <p class="addr-text">{{ a.addr }}</p>
              <div class="addr-actions">
                <button class="action-link" @click="alert('编辑')">编辑</button>
                <button class="action-link danger" @click="alert('删除')">删除</button>
                <button v-if="!a.default" class="action-link" @click="alert('设为默认')">设为默认</button>
              </div>
            </div>
          </div>
        </section>

        <!-- 我的优惠券 -->
        <section v-if="activeMenu === 'coupon'" class="content-section">
          <h3>我的优惠券</h3>
          <div class="coupon-list">
            <div v-for="c in coupons" :key="c.id" class="coupon-card" :class="{ used: c.used }">
              <div class="coupon-left">
                <span class="coupon-amount" v-if="c.discount">¥{{ c.discount }}</span>
                <span class="coupon-amount" v-else>5折</span>
                <span class="coupon-cond">满{{ c.min }}可用</span>
              </div>
              <div class="coupon-right">
                <strong>{{ c.name }}</strong>
                <span class="coupon-expire">有效期至 {{ c.expire }}</span>
                <button v-if="!c.used" class="use-btn">去使用</button>
                <span v-else class="used-label">已使用</span>
              </div>
            </div>
          </div>
        </section>

        <!-- 我的积分 -->
        <section v-if="activeMenu === 'points'" class="content-section">
          <h3>我的积分</h3>
          <div class="points-summary">
            <div class="points-total">
              <span class="points-num">{{ totalPoints }}</span>
              <span>可用积分</span>
            </div>
            <button class="exchange-btn" @click="alert('积分兑换')">积分兑换</button>
          </div>
          <div class="points-history">
            <div v-for="(h, i) in pointsHistory" :key="i" class="history-row">
              <div class="history-desc">
                <span>{{ h.desc }}</span>
                <small>{{ h.date }}</small>
              </div>
              <span class="history-points" :class="h.points > 0 ? 'plus' : 'minus'">
                {{ h.points > 0 ? '+' : '' }}{{ h.points }}
              </span>
            </div>
          </div>
        </section>

        <!-- 账户安全 -->
        <section v-if="activeMenu === 'security'" class="content-section">
          <h3>账户安全</h3>
          <div class="security-list">
            <div class="security-row">
              <div><strong>登录密码</strong><span>定期修改密码保障账户安全</span></div>
              <button class="change-btn" @click="alert('修改密码')">修改</button>
            </div>
            <div class="security-row">
              <div><strong>手机绑定</strong><span>{{ userInfo.phone }}</span></div>
              <button class="change-btn" @click="alert('更换手机')">更换</button>
            </div>
            <div class="security-row">
              <div><strong>邮箱绑定</strong><span>{{ userInfo.email }}</span></div>
              <button class="change-btn" @click="alert('更换邮箱')">更换</button>
            </div>
          </div>
        </section>
      </main>
    </div>
  </div>
</template>

<style scoped>
.profile-page { }
.profile-layout { display: grid; grid-template-columns: 220px 1fr; gap: 20px; }

.profile-sidebar { display: flex; flex-direction: column; gap: 12px; }
.profile-card { background: #fff; border-radius: 14px; padding: 24px 16px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.profile-avatar { width: 56px; height: 56px; border-radius: 50%; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700; }
.profile-card strong { font-size: 15px; }
.member-tag { font-size: 11px; color: #d9a86c; background: rgba(217,168,108,0.1); padding: 2px 10px; border-radius: 10px; font-weight: 600; }

.profile-menu { background: #fff; border-radius: 14px; padding: 8px; display: flex; flex-direction: column; gap: 2px; }
.menu-item { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 8px; border: none; background: transparent; cursor: pointer; font-size: 13px; color: #666; transition: 160ms; text-align: left; }
.menu-item:hover { background: #f8f9fa; }
.menu-item.active { background: rgba(20,120,108,0.08); color: #14786c; font-weight: 600; }
.menu-item.active svg { stroke: #14786c; }

.profile-content { }
.content-section { background: #fff; border-radius: 14px; padding: 24px; }
.content-section h3 { margin: 0 0 20px; font-size: 17px; }
.section-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.section-head h3 { margin: 0; }

/* 个人信息 */
.info-grid { display: flex; flex-direction: column; gap: 0; }
.info-row { display: grid; grid-template-columns: 100px 1fr; padding: 14px 0; border-bottom: 1px solid #f5f5f5; }
.info-row label { font-size: 13px; color: #999; }
.info-row span { font-size: 13px; }
.edit-btn { margin-top: 16px; display: flex; align-items: center; gap: 5px; padding: 8px 20px; border-radius: 8px; border: 1px solid rgba(20,120,108,0.3); background: rgba(20,120,108,0.06); color: #14786c; cursor: pointer; font-size: 13px; font-weight: 600; }

/* 地址 */
.add-btn { display: flex; align-items: center; gap: 4px; padding: 7px 16px; border-radius: 8px; border: 1px solid rgba(20,120,108,0.3); background: rgba(20,120,108,0.06); color: #14786c; cursor: pointer; font-size: 12px; font-weight: 600; }
.address-list { display: flex; flex-direction: column; gap: 12px; }
.address-card { padding: 16px; border-radius: 10px; border: 1px solid #eee; }
.addr-header { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.addr-header strong { font-size: 14px; }
.addr-header span { font-size: 13px; color: #999; }
.default-tag { font-size: 10px; color: #14786c; background: rgba(20,120,108,0.08); padding: 2px 8px; border-radius: 4px; font-weight: 600; }
.addr-text { font-size: 13px; color: #666; margin: 0 0 10px; line-height: 1.6; }
.addr-actions { display: flex; gap: 12px; }
.action-link { border: none; background: transparent; color: #2563eb; cursor: pointer; font-size: 12px; padding: 0; }
.action-link.danger { color: #c45757; }

/* 优惠券 */
.coupon-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.coupon-card { display: flex; border-radius: 12px; overflow: hidden; border: 1px solid #eee; }
.coupon-card.used { opacity: 0.5; }
.coupon-left { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; padding: 16px; display: flex; flex-direction: column; align-items: center; justify-content: center; min-width: 80px; }
.coupon-amount { font-size: 22px; font-weight: 700; }
.coupon-cond { font-size: 10px; opacity: 0.8; }
.coupon-right { flex: 1; padding: 14px; display: flex; flex-direction: column; gap: 4px; }
.coupon-right strong { font-size: 14px; }
.coupon-expire { font-size: 11px; color: #999; }
.use-btn { margin-top: 6px; padding: 5px 14px; border-radius: 6px; border: none; background: rgba(20,120,108,0.1); color: #14786c; cursor: pointer; font-size: 12px; font-weight: 600; width: fit-content; }
.used-label { font-size: 12px; color: #999; margin-top: 6px; }

/* 积分 */
.points-summary { display: flex; align-items: center; justify-content: space-between; padding: 20px; background: linear-gradient(135deg, rgba(20,120,108,0.06), rgba(217,168,108,0.06)); border-radius: 12px; margin-bottom: 20px; }
.points-total { display: flex; flex-direction: column; }
.points-num { font-size: 36px; font-weight: 700; color: #14786c; }
.points-summary span { font-size: 13px; color: #888; }
.exchange-btn { padding: 10px 24px; border-radius: 10px; border: none; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; cursor: pointer; font-weight: 600; }
.points-history { display: flex; flex-direction: column; }
.history-row { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid #f5f5f5; }
.history-desc { display: flex; flex-direction: column; }
.history-desc span { font-size: 13px; }
.history-desc small { font-size: 11px; color: #bbb; }
.history-points { font-size: 15px; font-weight: 700; }
.history-points.plus { color: #14786c; }
.history-points.minus { color: #c45757; }

/* 安全 */
.security-list { display: flex; flex-direction: column; }
.security-row { display: flex; justify-content: space-between; align-items: center; padding: 16px 0; border-bottom: 1px solid #f5f5f5; }
.security-row div { display: flex; flex-direction: column; gap: 4px; }
.security-row strong { font-size: 14px; }
.security-row span { font-size: 12px; color: #999; }
.change-btn { padding: 6px 16px; border-radius: 6px; border: 1px solid #eee; background: #fff; cursor: pointer; font-size: 12px; color: #666; transition: 160ms; }
.change-btn:hover { border-color: #14786c; color: #14786c; }

@media (max-width: 768px) {
  .profile-layout { grid-template-columns: 1fr; }
  .coupon-list { grid-template-columns: 1fr; }
}
</style>
