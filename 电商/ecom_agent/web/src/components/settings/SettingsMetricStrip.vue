<script setup lang="ts">
import { ClipboardCheck, HeartPulse, Timer, Users } from "lucide-vue-next";
import { computed, type Component } from "vue";

import type { DashboardOverview } from "@/types";

const props = defineProps<{
  overview: DashboardOverview | null;
  healthStatus: "checking" | "online" | "offline";
  responseMs: number | null;
}>();

interface MetricItem {
  label: string;
  value: string;
  unit?: string;
  detail: string;
  note: string;
  icon: Component;
  tone: "green" | "blue" | "orange" | "violet";
}

const metrics = computed<MetricItem[]>(() => [
  {
    label: "服务健康",
    value: props.healthStatus === "online" ? "正常" : props.healthStatus === "checking" ? "检查中" : "异常",
    detail: props.healthStatus === "online" ? "核心服务响应正常" : "等待服务恢复",
    note: props.overview?.service.status === "ok" ? "在线" : "未连接",
    icon: HeartPulse,
    tone: "green",
  },
  {
    label: "实测延迟",
    value: props.responseMs == null ? "—" : String(props.responseMs),
    unit: props.responseMs == null ? undefined : "ms",
    detail: "本次健康检查往返",
    note: "实时探测",
    icon: Timer,
    tone: "blue",
  },
  {
    label: "待人工介入",
    value: String(props.overview?.pending_interventions.length ?? 0),
    detail: "等待人工处理事项",
    note: "实时队列",
    icon: ClipboardCheck,
    tone: "orange",
  },
  {
    label: "活跃会话",
    value: String(props.overview?.service.active_sessions ?? 0),
    detail: "当前内存会话数",
    note: "实时状态",
    icon: Users,
    tone: "violet",
  },
]);
</script>

<template>
  <section class="settings-metric-grid" aria-label="运行指标">
    <article v-for="metric in metrics" :key="metric.label" class="settings-metric-card" :class="metric.tone">
      <span><component :is="metric.icon" :size="25" :stroke-width="1.8" /></span>
      <div>
        <header><strong>{{ metric.label }}</strong><em>{{ metric.note }}</em></header>
        <p><b>{{ metric.value }}</b><small v-if="metric.unit">{{ metric.unit }}</small></p>
        <footer>{{ metric.detail }}</footer>
      </div>
    </article>
  </section>
</template>
