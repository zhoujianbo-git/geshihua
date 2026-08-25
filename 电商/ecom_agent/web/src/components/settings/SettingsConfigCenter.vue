<script setup lang="ts">
import { Bot, ChartNoAxesCombined, Code2, Link2, Server, ShieldCheck } from "lucide-vue-next";
import { computed, type Component } from "vue";

import type { ConsoleSettingsData, DashboardOverview } from "@/types";

const props = defineProps<{
  overview: DashboardOverview | null;
  settings: ConsoleSettingsData | null;
  healthStatus: "checking" | "online" | "offline";
}>();

const emit = defineEmits<{ open: [id: string] }>();

interface ConfigCard {
  id: string;
  title: string;
  description: string;
  status: string;
  action: string;
  tone: string;
  icon: Component;
}

const cards = computed<ConfigCard[]>(() => [
  {
    id: "service",
    title: "服务配置",
    description: `FastAPI 服务运行于端口 ${props.settings?.service.port ?? props.overview?.service.port ?? "—"}，提供控制台与 Agent 接口。`,
    status: props.healthStatus === "online" ? "已生效" : "未连接",
    action: "配置",
    tone: "blue",
    icon: Server,
  },
  {
    id: "feishu",
    title: "飞书接入",
    description: "管理飞书应用配置、事件长连接与网页应用入口。",
    status: props.overview?.feishu.thread_running ? "已连接" : props.overview?.feishu.configured ? "已配置" : "未配置",
    action: "配置",
    tone: "blue",
    icon: Bot,
  },
  {
    id: "webapp",
    title: "Web 应用入口",
    description: "管理开发者控制台与飞书网页应用的访问地址。",
    status: props.healthStatus === "online" ? "可访问" : "不可访问",
    action: "查看",
    tone: "cyan",
    icon: Link2,
  },
  {
    id: "n8n",
    title: "n8n 自动化",
    description: "查看同步、审批与回调工作流的实际配置状态。",
    status: props.settings?.n8n.configured ? "已配置" : "未配置",
    action: "查看",
    tone: "violet",
    icon: Code2,
  },
  {
    id: "llm",
    title: "模型服务",
    description: "查看 Agent 当前模型与兼容 API 的脱敏配置状态。",
    status: props.settings?.llm.configured ? "已配置" : "未配置",
    action: "查看",
    tone: "green",
    icon: ShieldCheck,
  },
  {
    id: "logging",
    title: "日志与监控",
    description: "查看 SQLite、知识目录和服务运行状态。",
    status: props.settings?.storage.database_exists ? "存储可用" : "待检查",
    action: "查看",
    tone: "orange",
    icon: ChartNoAxesCombined,
  },
]);
</script>

<template>
  <section class="panel settings-config-panel">
    <header><h2>配置中心</h2></header>
    <div class="settings-config-grid">
      <article v-for="card in cards" :key="card.id">
        <span class="settings-config-icon" :class="card.tone"><component :is="card.icon" :size="26" /></span>
        <div>
          <strong>{{ card.title }}</strong>
          <p>{{ card.description }}</p>
        </div>
        <footer><span><i></i>{{ card.status }}</span><button type="button" @click="emit('open', card.id)">{{ card.action }}</button></footer>
      </article>
    </div>
  </section>
</template>
