<script setup lang="ts">
import { Bot, Radio, Users } from "lucide-vue-next";

defineProps<{
  agentCount: number;
  activeSessions?: number;
  online: boolean;
}>();

const items = [
  { key: "agents", label: "业务 Agent", detail: "当前已注册", icon: Bot, tone: "blue" },
  { key: "sessions", label: "活跃会话", detail: "当前服务内存会话", icon: Users, tone: "violet" },
  { key: "service", label: "服务状态", detail: "FastAPI 对话入口", icon: Radio, tone: "green" },
] as const;
</script>

<template>
  <section class="chat-reference-metrics" aria-label="对话服务指标">
    <article v-for="item in items" :key="item.key" class="chat-reference-metric">
      <span class="chat-reference-metric-icon" :class="item.tone"><component :is="item.icon" :size="23" :stroke-width="1.8" /></span>
      <div><strong>{{ item.label }}</strong><small>{{ item.detail }}</small></div>
      <b v-if="item.key === 'agents'">{{ agentCount || '—' }}</b>
      <b v-else-if="item.key === 'sessions'">{{ activeSessions ?? '—' }}</b>
      <b v-else>{{ online ? "正常" : "未连接" }}</b>
    </article>
  </section>
</template>
