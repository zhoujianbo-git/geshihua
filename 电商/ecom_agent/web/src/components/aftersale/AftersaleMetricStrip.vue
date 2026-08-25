<script setup lang="ts">
import { computed } from "vue";
import { Bot, Headphones, MessageCircleMore, RadioTower, Users } from "lucide-vue-next";

import type { AgentItem, DashboardOverview, Intervention } from "@/types";
import { formatNumber } from "@/utils/format";

const props = defineProps<{
  overview?: DashboardOverview | null;
  agents: readonly AgentItem[];
  pending: readonly Intervention[];
  online: boolean;
}>();

const items = computed(() => [
  { label: "待处理工单", value: formatNumber(props.pending.length, 0), detail: "人工介入请求", note: "当前筛选范围", icon: Headphones, tone: "orange" },
  { label: "活跃会话", value: formatNumber(props.overview?.service.active_sessions ?? 0, 0), detail: "全部业务会话", note: "服务内存状态", icon: MessageCircleMore, tone: "red" },
  { label: "业务 Agent", value: formatNumber(props.agents.length, 0), detail: "当前注册能力", note: props.agents.some((agent) => agent.id === "aftersale") ? "售后 Agent 已注册" : "售后 Agent 未注册", icon: Bot, tone: "blue" },
  { label: "自动化服务", value: props.online ? "正常" : "异常", detail: "FastAPI 服务入口", note: props.online ? "服务在线" : "等待连接", icon: RadioTower, tone: "green" },
  { label: "飞书通道", value: props.overview?.feishu.thread_running ? "已连接" : "未连接", detail: "机器人事件长连接", note: props.overview?.feishu.configured ? "应用已配置" : "应用未配置", icon: Users, tone: "violet" },
]);
</script>

<template>
  <section class="aftersale-metric-grid" aria-label="售后指标">
    <article v-for="item in items" :key="item.label" class="aftersale-metric-card" :class="item.tone">
      <span><component :is="item.icon" :size="22" :stroke-width="1.9" /></span>
      <div><header><strong>{{ item.label }}</strong><small>{{ item.note }}</small></header><b>{{ item.value }}</b><p>{{ item.detail }}</p></div>
    </article>
  </section>
</template>
