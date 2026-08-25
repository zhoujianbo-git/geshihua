<script setup>
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import SvgIcon from "../components/SvgIcon.vue";
import StorePage from "../pages/StorePage.vue";
import CartPage from "../pages/CartPage.vue";
import MyOrdersPage from "../pages/MyOrdersPage.vue";
import ProfilePage from "../pages/ProfilePage.vue";
import MessagesPage from "../pages/MessagesPage.vue";

const props = defineProps({
  session: { type: Object, required: true }
});
const emit = defineEmits(["logout"]);
const route = useRoute();
const router = useRouter();

const navLinks = [
  { path: "/store/home", label: "首页", icon: "home" },
  { path: "/store/orders", label: "我的订单", icon: "clipboard" },
  { path: "/store/cart", label: "购物车", icon: "cart" },
  { path: "/store/messages", label: "消息", icon: "mail" },
  { path: "/store/profile", label: "个人中心", icon: "user" }
];

const pageMap = {
  "/store/home": StorePage,
  "/store/cart": CartPage,
  "/store/orders": MyOrdersPage,
  "/store/profile": ProfilePage,
  "/store/messages": MessagesPage
};

const currentComponent = computed(() => {
  return pageMap[route.path] || StorePage;
});

const isActive = (path) => route.path === path || route.path.startsWith(path + "/");
const currentTitle = computed(() => {
  const link = navLinks.find(l => isActive(l.path));
  return link ? link.label : "商城";
});

function navigateTo(path) {
  router.push(path);
}
</script>

<template>
  <div class="client-shell">
    <!-- 顶部导航栏 -->
    <header class="client-header">
      <div class="client-header-inner">
        <!-- 左侧品牌图标贴左 -->
        <a class="client-brand" @click.prevent="navigateTo('/store/home')">
          <div class="brand-icon">
            <SvgIcon name="store" size="20" color="#fff" />
          </div>
          <span>美妆自营商城</span>
        </a>

        <!-- 搜索栏居中 -->
        <div class="client-search">
          <SvgIcon name="search" size="16" color="#a29bfe" />
          <input placeholder="搜索商品、品牌、成分..." />
          <button class="search-btn">搜索</button>
        </div>

        <!-- 右侧组件贴右 -->
        <div class="client-actions">
          <a class="action-item" @click.prevent="navigateTo('/store/cart')">
            <SvgIcon name="cart" size="18" />
            <span>购物车</span>
          </a>
          <a class="action-item" @click.prevent="navigateTo('/store/orders')">
            <SvgIcon name="clipboard" size="18" />
            <span>订单</span>
          </a>
          <a class="action-item" @click.prevent="navigateTo('/store/messages')">
            <SvgIcon name="mail" size="18" />
            <span>消息</span>
          </a>
          <a class="action-item" @click.prevent="navigateTo('/store/profile')">
            <div class="user-avatar">{{ session.name?.charAt(0) || 'U' }}</div>
            <span>{{ session.name }}</span>
          </a>
          <button class="logout-btn" @click="emit('logout')">
            <SvgIcon name="logOut" size="16" />
          </button>
        </div>
      </div>
    </header>

    <!-- 页面内容 -->
    <main class="client-main">
      <component :is="currentComponent" />
    </main>

    <!-- 底部 -->
    <footer class="client-footer">
      <div class="client-footer-inner">
        <div class="footer-links">
          <span>关于我们</span><span>|</span><span>联系客服</span><span>|</span><span>隐私政策</span><span>|</span><span>用户协议</span>
        </div>
        <p class="footer-copyright">© 2026 美妆自营商城系统</p>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.client-shell { min-height: 100vh; background: #f5f5f7; display: flex; flex-direction: column; }

/* Header */
.client-header { background: linear-gradient(135deg, #fff, #fef9f7); border-bottom: 1px solid rgba(225,112,85,0.1); position: sticky; top: 0; z-index: 100; box-shadow: 0 2px 8px rgba(225,112,85,0.06); }
.client-header-inner { max-width: 1400px; margin: 0 auto; padding: 0 16px; display: flex; align-items: center; height: 56px; gap: 16px; }

.client-brand { display: flex; align-items: center; gap: 8px; cursor: pointer; flex-shrink: 0; }
.brand-icon { width: 32px; height: 32px; border-radius: 8px; background: linear-gradient(135deg, #e17055, #fd79a8); display: flex; align-items: center; justify-content: center; }
.client-brand span { font-size: 15px; font-weight: 700; color: #2d3436; }

/* 搜索栏居中 */
.client-search { flex: 1; max-width: 480px; margin: 0 auto; display: flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 24px; border: 2px solid rgba(162,155,254,0.25); background: #fff; transition: border-color 200ms; }
.client-search:focus-within { border-color: #a29bfe; }
.client-search input { border: none; outline: none; flex: 1; font-size: 13px; background: transparent; color: #2d3436; }
.search-btn { padding: 5px 14px; border-radius: 16px; border: none; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; cursor: pointer; font-size: 12px; font-weight: 600; }

/* 右侧组件贴右 */
.client-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; margin-left: auto; }
.action-item { display: flex; align-items: center; gap: 4px; padding: 6px 10px; border-radius: 8px; font-size: 12px; color: #636e72; cursor: pointer; transition: 160ms; text-decoration: none; white-space: nowrap; }
.action-item:hover { background: rgba(108,92,231,0.06); color: #6c5ce7; }
.action-item svg { stroke: #636e72; }
.action-item:hover svg { stroke: #6c5ce7; }
.user-avatar { width: 28px; height: 28px; border-radius: 50%; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700; }
.logout-btn { padding: 6px; border: 1px solid #ffe0d6; border-radius: 8px; background: #fff; color: #999; cursor: pointer; display: flex; align-items: center; transition: 160ms; }
.logout-btn:hover { color: #d63031; border-color: rgba(214,48,49,0.3); }

/* Main */
.client-main { flex: 1; max-width: 1400px; width: 100%; margin: 0 auto; padding: 16px; }

/* Footer */
.client-footer { background: #fff; border-top: 1px solid #eee; padding: 20px; margin-top: auto; }
.client-footer-inner { max-width: 1200px; margin: 0 auto; text-align: center; }
.footer-links { display: flex; justify-content: center; gap: 12px; font-size: 12px; color: #999; margin-bottom: 8px; }
.footer-links span { cursor: pointer; }
.footer-links span:hover { color: #14786c; }
.footer-copyright { font-size: 11px; color: #ccc; margin: 0; }

@media (max-width: 768px) {
  .client-search { max-width: 200px; }
  .action-item span { display: none; }
  .client-header-inner { gap: 8px; padding: 0 10px; }
}
</style>
