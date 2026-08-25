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
        <a class="client-brand" @click.prevent="navigateTo('/store/home')">
          <div class="brand-icon">
            <SvgIcon name="store" size="20" color="#fff" />
          </div>
          <span>美妆自营商城</span>
        </a>

        <nav class="client-nav">
          <a
            v-for="link in navLinks" :key="link.path"
            class="client-nav-link"
            :class="{ active: isActive(link.path) }"
            @click.prevent="navigateTo(link.path)"
          >
            <SvgIcon :name="link.icon" size="17" />
            <span>{{ link.label }}</span>
          </a>
        </nav>

        <div class="client-user">
          <div class="user-info">
            <div class="user-avatar">{{ session.name?.charAt(0) || 'U' }}</div>
            <div class="user-detail">
              <strong>{{ session.name }}</strong>
              <small>{{ session.role }}</small>
            </div>
          </div>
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
          <span>关于我们</span>
          <span>|</span>
          <span>联系客服</span>
          <span>|</span>
          <span>隐私政策</span>
          <span>|</span>
          <span>用户协议</span>
        </div>
        <p class="footer-copyright">© 2026 美妆自营商城系统</p>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.client-shell { min-height: 100vh; background: #f5f5f7; display: flex; flex-direction: column; }

/* Header */
.client-header { background: #fff; border-bottom: 1px solid #eee; position: sticky; top: 0; z-index: 100; box-shadow: 0 1px 4px rgba(0,0,0,0.04); }
.client-header-inner { max-width: 1200px; margin: 0 auto; padding: 0 20px; display: flex; align-items: center; height: 56px; gap: 24px; }

.client-brand { display: flex; align-items: center; gap: 8px; cursor: pointer; flex-shrink: 0; }
.brand-icon { width: 32px; height: 32px; border-radius: 8px; background: linear-gradient(135deg, #14786c, #17a698); display: flex; align-items: center; justify-content: center; }
.client-brand span { font-size: 15px; font-weight: 700; color: #1a1a2e; }

.client-nav { display: flex; gap: 2px; flex: 1; }
.client-nav-link { display: flex; align-items: center; gap: 5px; padding: 8px 14px; border-radius: 8px; font-size: 13px; color: #666; cursor: pointer; transition: 160ms; font-weight: 500; text-decoration: none; }
.client-nav-link:hover { background: #f5f5f5; color: #333; }
.client-nav-link.active { background: rgba(20,120,108,0.08); color: #14786c; font-weight: 600; }
.client-nav-link.active svg { stroke: #14786c; }

.client-user { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.user-info { display: flex; align-items: center; gap: 8px; }
.user-avatar { width: 32px; height: 32px; border-radius: 50%; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 700; }
.user-detail { display: flex; flex-direction: column; }
.user-detail strong { font-size: 13px; line-height: 1.2; }
.user-detail small { font-size: 11px; color: #999; }
.logout-btn { padding: 6px; border: 1px solid #eee; border-radius: 8px; background: #fff; color: #999; cursor: pointer; display: flex; align-items: center; transition: 160ms; }
.logout-btn:hover { color: #c45757; border-color: rgba(196,87,87,0.3); }

/* Main */
.client-main { flex: 1; max-width: 1200px; width: 100%; margin: 0 auto; padding: 20px; }

/* Footer */
.client-footer { background: #fff; border-top: 1px solid #eee; padding: 20px; margin-top: auto; }
.client-footer-inner { max-width: 1200px; margin: 0 auto; text-align: center; }
.footer-links { display: flex; justify-content: center; gap: 12px; font-size: 12px; color: #999; margin-bottom: 8px; }
.footer-links span { cursor: pointer; }
.footer-links span:hover { color: #14786c; }
.footer-copyright { font-size: 11px; color: #ccc; margin: 0; }

@media (max-width: 768px) {
  .client-nav-link span { display: none; }
  .user-detail { display: none; }
}
</style>
