<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Bell,
  BookOpen,
  ClipboardCheck,
  Headphones,
  LayoutGrid,
  Menu,
  MessageSquareText,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Settings,
  ShieldCheck,
} from "lucide-vue-next";

import { useConsoleData } from "@/composables/useConsoleData";

const route = useRoute();
const router = useRouter();
const { overview, healthStatus } = useConsoleData();
const mobileOpen = ref(false);
const collapsed = ref(false);

const navigationGroups = [
  {
    label: "总览",
    items: [{ name: "dashboard", label: "工作台", icon: LayoutGrid }],
  },
  {
    label: "智能服务",
    items: [{ name: "chat", label: "智能对话", icon: MessageSquareText }],
  },
  {
    label: "数据管理",
    items: [
      { name: "sync", label: "数据同步", icon: RefreshCw },
      { name: "reconcile", label: "对账中心", icon: ClipboardCheck },
    ],
  },
  {
    label: "业务治理",
    items: [
      { name: "aftersale", label: "售后工单", icon: Headphones },
      { name: "risk", label: "风控中心", icon: ShieldCheck },
    ],
  },
  {
    label: "知识与配置",
    items: [
      { name: "knowledge", label: "知识库", icon: BookOpen },
      { name: "settings", label: "设置", icon: Settings },
    ],
  },
];

const connectionLabel = computed(() => {
  if (healthStatus.value === "checking") return "正在连接";
  if (healthStatus.value === "offline") return "服务未连接";
  if (!overview.value?.feishu.configured) return "飞书未配置";
  if (overview.value.feishu.thread_running) return "飞书已连接";
  return overview.value.feishu.last_error ? "飞书连接异常" : "飞书未连接";
});

const notificationCount = computed(
  () =>
    (overview.value?.metrics.high_severity_diffs ?? 0) +
    (overview.value?.pending_interventions.length ?? 0),
);

watch(
  () => route.name,
  () => {
    mobileOpen.value = false;
  },
);

function openAttention(): void {
  router.push({ name: overview.value?.pending_interventions.length ? "aftersale" : "risk" });
}
</script>

<template>
  <div class="app-shell">
    <button
      v-if="mobileOpen"
      class="mobile-backdrop"
      type="button"
      aria-label="关闭导航"
      @click="mobileOpen = false"
    ></button>

    <aside class="sidebar" :class="{ open: mobileOpen, collapsed }" aria-label="控制台导航">
      <div class="sidebar-brand" aria-label="Ecom Agent">
        <span class="brand-badge" aria-hidden="true">EA</span>
        <span class="brand-copy"><strong>Ecom Agent</strong><small>跨境电商智能平台</small></span>
      </div>

      <nav class="nav-list">
        <section v-for="group in navigationGroups" :key="group.label" class="nav-group">
          <p class="nav-group-title">{{ group.label }}</p>
          <RouterLink
            v-for="item in group.items"
            :key="item.name"
            :to="{ name: item.name }"
            class="nav-item"
            :aria-label="item.label"
            :title="collapsed ? item.label : undefined"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.8" />
            <span>{{ item.label }}</span>
          </RouterLink>
        </section>
      </nav>

      <button class="sidebar-collapse" type="button" :aria-label="collapsed ? '展开导航' : '收起导航'" @click="collapsed = !collapsed">
        <PanelLeftOpen v-if="collapsed" :size="17" />
        <PanelLeftClose v-else :size="17" />
        <span>收起导航</span>
      </button>
    </aside>

    <div class="workspace" :class="{ 'sidebar-collapsed': collapsed }">
      <header class="topbar">
        <div class="product-lockup">
          <button class="mobile-menu" type="button" aria-label="打开导航" @click="mobileOpen = true">
            <Menu :size="22" />
          </button>
          <strong>跨境电商 Agent 工作台</strong>
          <span class="feishu-status" :class="healthStatus">
            <span class="status-ring"><span></span></span>
            {{ connectionLabel }}
          </span>
        </div>

        <div class="topbar-actions">
          <button class="notification-button" type="button" aria-label="查看需要关注的事项" @click="openAttention">
            <Bell :size="21" :stroke-width="1.8" />
            <span v-if="notificationCount" class="notification-count">{{ Math.min(notificationCount, 99) }}</span>
          </button>
          <button class="operator-avatar" type="button" aria-label="运营设置" @click="router.push({ name: 'settings' })">
            运营
          </button>
        </div>
      </header>

      <main class="page-canvas">
        <slot />
      </main>
    </div>
  </div>
</template>
