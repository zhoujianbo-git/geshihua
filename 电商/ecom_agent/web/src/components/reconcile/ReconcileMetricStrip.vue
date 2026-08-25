<script setup lang="ts">
import { computed } from "vue";
import { HeartPulse, Rows3, ShieldAlert, TriangleAlert } from "lucide-vue-next";

import type { DashboardOverview, SyncTask } from "@/types";
import { formatNumber } from "@/utils/format";

const props = defineProps<{
  overview?: DashboardOverview | null;
  tasks: readonly SyncTask[];
  online: boolean;
}>();

const recognized = computed(() => props.tasks.filter((task) => ["missing_payment", "extra_payment", "low_roas"].includes(task.result ?? "")).length);
const coverage = computed(() => props.tasks.length ? recognized.value / props.tasks.length * 100 : 0);

const metrics = computed(() => [
  {
    label: "全部差异",
    value: formatNumber(props.overview?.metrics.reconcile_diffs ?? 0, 0),
    detail: "累计差异记录",
    change: `${props.tasks.length} 条最近记录`,
    icon: ShieldAlert,
    tone: "red",
  },
  {
    label: "高优先级",
    value: formatNumber(props.overview?.metrics.high_severity_diffs ?? 0, 0),
    detail: "需要人工复核",
    change: "当前累计",
    icon: TriangleAlert,
    tone: "orange",
  },
  {
    label: "同步健康度",
    value: props.online ? "正常" : "异常",
    detail: "控制台数据服务",
    change: props.online ? "服务在线" : "等待连接",
    icon: HeartPulse,
    tone: "green",
  },
  {
    label: "规则覆盖率",
    value: `${formatNumber(coverage.value, 1)}%`,
    detail: "最近记录已归类",
    change: `${recognized.value}/${props.tasks.length || 0} 条`,
    icon: Rows3,
    tone: "violet",
  },
]);
</script>

<template>
  <section class="reconcile-metric-grid" aria-label="对账指标">
    <article v-for="metric in metrics" :key="metric.label" class="reconcile-metric-card" :class="metric.tone">
      <span class="reconcile-metric-icon"><component :is="metric.icon" :size="22" :stroke-width="1.9" /></span>
      <div>
        <header><strong>{{ metric.label }}</strong><small>{{ metric.change }}</small></header>
        <b>{{ metric.value }}</b>
        <p>{{ metric.detail }}</p>
      </div>
    </article>
  </section>
</template>
