<script setup>
import { computed, ref } from "vue";
import { RouterLink, RouterView, useRoute } from "vue-router";
import { navItems, roleOptions } from "../data/mockData";
import SvgIcon from "../components/SvgIcon.vue";

const props = defineProps({
  session: { type: Object, required: true }
});
const emit = defineEmits(["logout", "role-change"]);
const route = useRoute();
const sidebarCollapsed = ref(true);
const showUserMenu = ref(false);

const currentNav = computed(() => {
  return navItems.find((item) => route.path.startsWith(item.path)) || navItems[0];
});

const visibleNavItems = computed(() => {
  return navItems.filter((item) => item.roles.includes(props.session.role));
});

// 导航分组
const navGroups = computed(() => {
  const items = visibleNavItems.value;
  const core = items.filter(i => ["/dashboard", "/merchant", "/chat", "/tasks"].includes(i.path));
  const business = items.filter(i => ["/operations", "/procurement", "/logistics", "/finance", "/service"].includes(i.path));
  const system = items.filter(i => ["/knowledge", "/approvals", "/workflow", "/admin"].includes(i.path));
  return [
    { label: "常用功能", items: core },
    { label: "业务模块", items: business },
    { label: "系统设置", items: system }
  ].filter(g => g.items.length > 0);
});

const breadcrumb = computed(() => {
  const nav = currentNav.value;
  return nav ? `首页 / ${nav.label}` : "首页";
});
</script>

<template>
  <div class="shell">
    <!-- 顶部导航栏（始终全宽） -->
    <header class="topbar">
      <div class="topbar-left">
        <button class="toggle-btn" @click="sidebarCollapsed = !sidebarCollapsed" :title="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'">
          <SvgIcon :name="sidebarCollapsed ? 'menu' : 'close'" size="18" />
        </button>
        <span class="breadcrumb">{{ breadcrumb }}</span>
        <h2>{{ currentNav.label }}</h2>
      </div>

      <div class="top-actions">
        <!-- 通知铃铛 -->
        <button class="icon-btn" title="通知">
          <SvgIcon name="bell" size="18" />
          <span class="notify-dot" />
        </button>

        <!-- 角色切换 -->
        <div class="role-box">
          <SvgIcon name="grid" size="14" color="#999" />
          <select :value="session.role" @change="emit('role-change', $event.target.value)">
            <option v-for="role in roleOptions" :key="role" :value="role">{{ role }}</option>
          </select>
        </div>

        <!-- 用户菜单 -->
        <div class="user-menu-wrap">
          <button class="user-btn" @click="showUserMenu = !showUserMenu">
            <div class="user-avatar-sm">{{ session.name?.charAt(0) || 'U' }}</div>
            <div class="user-text">
              <strong>{{ session.name }}</strong>
              <small>{{ session.role }}</small>
            </div>
            <SvgIcon name="chevronDown" size="14" color="#999" />
          </button>
          <div v-if="showUserMenu" class="user-dropdown">
            <button class="dropdown-item" @click="showUserMenu = false">
              <SvgIcon name="user" size="15" /> 个人中心
            </button>
            <button class="dropdown-item" @click="showUserMenu = false">
              <SvgIcon name="helpCircle" size="15" /> 帮助中心
            </button>
            <div class="dropdown-divider" />
            <button class="dropdown-item danger" @click="emit('logout'); showUserMenu = false">
              <SvgIcon name="logOut" size="15" /> 退出登录
            </button>
          </div>
        </div>
      </div>
    </header>

    <!-- 侧边栏（展开时显示，位于顶栏下方） -->
    <aside v-if="!sidebarCollapsed" class="sidebar">
      <!-- Logo -->
      <div class="brand-card">
        <div class="brand-mark">AG</div>
        <div class="brand-text">
          <p class="eyebrow">Beauty Mall</p>
          <h1>美妆商城后台</h1>
        </div>
      </div>

      <!-- 分组导航 -->
      <div v-for="group in navGroups" :key="group.label" class="side-block">
        <p class="side-title">{{ group.label }}</p>
        <nav class="nav-list">
          <RouterLink
            v-for="item in group.items" :key="item.path"
            :to="item.path"
            class="nav-item"
            active-class="active"
          >
            <SvgIcon :name="item.icon || 'home'" size="18" />
            <span>{{ item.label }}</span>
            <small>{{ item.hint }}</small>
          </RouterLink>
        </nav>
      </div>
    </aside>

    <!-- 主内容区 -->
    <main class="main" :class="{ 'full-width': sidebarCollapsed }">
      <div class="content-area">
        <RouterView v-slot="{ Component }">
          <keep-alive :include="['ChatPage']">
            <component :is="Component" />
          </keep-alive>
        </RouterView>
      </div>
    </main>
  </div>
</template>

<style scoped>
.shell {
  display: grid;
  grid-template-columns: 240px 1fr;
  grid-template-rows: 56px 1fr;
  height: 100vh;
  overflow: hidden;
  transition: grid-template-columns 220ms ease;
}
.shell:has(.main.full-width) {
  grid-template-columns: 0 1fr;
}

/* 顶栏：始终跨两列全宽 */
.topbar {
  grid-column: 1 / -1;
  grid-row: 1;
  display: flex; justify-content: space-between; align-items: center;
  padding: 0 20px; background: #fff;
  border-bottom: 1px solid #eee; flex-shrink: 0;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
  height: 56px;
  z-index: 10;
}
.topbar-left { display: flex; align-items: center; gap: 10px; }
.breadcrumb { font-size: 11px; color: #999; }
.topbar h2 { margin: 0; font-size: 17px; }

.toggle-btn {
  width: 34px; height: 34px; border-radius: 8px;
  border: 1px solid #e2e8f0; background: #fff; color: #64748b;
  cursor: pointer; display: flex; align-items: center; justify-content: center;
  transition: 160ms; flex-shrink: 0;
}
.toggle-btn:hover { background: #f1f5f9; color: #1e293b; border-color: #14786c; }

/* 侧边栏：位于顶栏下方 */
.sidebar {
  grid-column: 1;
  grid-row: 2;
  background: #1a1a2e;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 10px;
  transition: all 220ms ease;
}

.brand-card {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  border-radius: 12px;
  background: rgba(255,255,255,0.06);
  margin-bottom: 4px;
}
.brand-mark {
  width: 34px; height: 34px;
  border-radius: 10px;
  display: grid; place-items: center;
  color: #fff; font-weight: 700; font-size: 12px;
  background: linear-gradient(135deg, #17a698, #11756a);
  flex-shrink: 0;
}
.brand-text { min-width: 0; }
.brand-card h1 { margin: 2px 0 0; font-size: 13px; color: #fff; line-height: 1.3; white-space: nowrap; }
.brand-card .eyebrow { color: rgba(255,255,255,0.5); font-size: 10px; margin: 0; }

.side-block { display: flex; flex-direction: column; gap: 2px; }
.side-title { margin: 8px 12px 4px; font-size: 10px; text-transform: uppercase; letter-spacing: 0.1em; color: rgba(255,255,255,0.3); }

.nav-list { display: grid; gap: 2px; }
.nav-item {
  display: grid;
  grid-template-columns: 22px 1fr;
  gap: 2px 10px;
  align-items: center;
  padding: 9px 12px;
  border-radius: 10px;
  border: none;
  background: transparent;
  transition: 160ms ease;
  font-size: 13px;
  color: rgba(255,255,255,0.65);
  text-decoration: none;
}
.nav-item > svg { grid-row: 1 / 3; color: rgba(255,255,255,0.4); }
.nav-item.active > svg { color: #17a698; }
.nav-item small { color: rgba(255,255,255,0.3); font-size: 11px; }
.nav-item:hover { background: rgba(255,255,255,0.06); color: #fff; }
.nav-item:hover > svg { color: rgba(255,255,255,0.7); }
.nav-item.active { background: rgba(23,166,152,0.15); color: #fff; }

/* Main */
.main {
  grid-column: 2;
  grid-row: 2;
  overflow-y: auto;
  display: flex; flex-direction: column; background: #f5f5f7;
}
.main.full-width {
  grid-column: 1 / -1;
}

.top-actions { display: flex; gap: 8px; align-items: center; }

.icon-btn {
  width: 36px; height: 36px; border-radius: 10px; border: 1px solid #eee;
  background: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center;
  position: relative; color: #666; transition: 160ms;
}
.icon-btn:hover { border-color: #14786c; color: #14786c; }
.notify-dot { position: absolute; top: 6px; right: 6px; width: 8px; height: 8px; border-radius: 50%; background: #c45757; border: 2px solid #fff; }

.role-box {
  display: flex; gap: 6px; align-items: center;
  padding: 7px 12px; border-radius: 10px;
  background: #fff; border: 1px solid #eee;
}
.role-box select { padding: 4px 8px; border-radius: 6px; border: 1px solid #eee; background: #fff; font-size: 12px; }

.user-menu-wrap { position: relative; }
.user-btn {
  display: flex; align-items: center; gap: 8px;
  padding: 5px 10px 5px 5px; border-radius: 10px;
  border: 1px solid #eee; background: #fff; cursor: pointer; transition: 160ms;
}
.user-btn:hover { border-color: #ddd; }
.user-avatar-sm {
  width: 30px; height: 30px; border-radius: 50%;
  background: linear-gradient(135deg, #14786c, #17a698); color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700;
}
.user-text { display: flex; flex-direction: column; text-align: left; }
.user-text strong { font-size: 12px; line-height: 1.2; }
.user-text small { font-size: 10px; color: #999; }

.user-dropdown {
  position: absolute; top: 100%; right: 0; margin-top: 6px;
  background: #fff; border-radius: 12px; border: 1px solid #eee;
  box-shadow: 0 8px 24px rgba(0,0,0,0.1); min-width: 180px; z-index: 200;
  padding: 6px; overflow: hidden;
}
.dropdown-item {
  display: flex; align-items: center; gap: 8px;
  width: 100%; padding: 10px 14px; border: none; background: transparent;
  cursor: pointer; font-size: 13px; color: #555; border-radius: 8px; transition: 160ms;
}
.dropdown-item:hover { background: #f8f9fa; }
.dropdown-item.danger { color: #c45757; }
.dropdown-item.canger:hover { background: rgba(196,87,87,0.06); }
.dropdown-divider { height: 1px; background: #f0f0f0; margin: 4px 8px; }

.content-area { height: 100%; padding: 20px 24px; display: flex; flex-direction: column; }

@media (max-width: 900px) {
  .shell { grid-template-columns: 0 1fr; }
  .sidebar { display: none; }
  .main { grid-column: 1 / -1; }
}
</style>
