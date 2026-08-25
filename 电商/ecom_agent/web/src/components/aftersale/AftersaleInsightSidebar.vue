<script setup lang="ts">
import { computed } from "vue";
import { CircleHelp } from "lucide-vue-next";

import type { AgentItem, DashboardOverview, Intervention } from "@/types";

const props = defineProps<{
  overview?: DashboardOverview | null;
  agents: readonly AgentItem[];
  pending: readonly Intervention[];
  online: boolean;
}>();

const aftersaleReady = computed(() => props.agents.some((agent) => agent.id === "aftersale"));
const radarAxes = computed(() => [
  { label: "活跃会话", value: props.overview?.service.active_sessions ?? 0 },
  { label: "注册 Agent", value: props.agents.length },
  { label: "待人工审批", value: props.pending.length },
  { label: "服务状态", value: props.online ? 1 : 0 },
  { label: "飞书连接", value: props.overview?.feishu.thread_running ? 1 : 0 },
]);
const radarMax = computed(() => Math.max(1, ...radarAxes.value.map((axis) => axis.value)));

function point(index: number, ratio: number, radius = 70): { x: number; y: number } {
  const angle = (-90 + index * 72) * Math.PI / 180;
  return { x: 160 + Math.cos(angle) * radius * ratio, y: 108 + Math.sin(angle) * radius * ratio };
}
function polygon(ratio: number): string {
  return radarAxes.value.map((_, index) => { const p = point(index, ratio); return `${p.x.toFixed(1)},${p.y.toFixed(1)}`; }).join(" ");
}
const radarValue = computed(() => radarAxes.value.map((axis, index) => { const p = point(index, axis.value / radarMax.value); return `${p.x.toFixed(1)},${p.y.toFixed(1)}`; }).join(" "));
const labelPoints = computed(() => radarAxes.value.map((axis, index) => ({ ...axis, ...point(index, 1, 102) })));

function reasonType(reason: string): string {
  return reason.split(":")[0]?.trim() || "人工介入";
}
const requestTypes = computed(() => {
  const map = new Map<string, number>();
  props.pending.forEach((item) => map.set(reasonType(item.reason), (map.get(reasonType(item.reason)) ?? 0) + 1));
  return [...map].map(([label, count], index) => ({ label, count, color: ["#2f6feb", "#7057d9", "#32b58b", "#ff9d2e"][index % 4] }));
});
const donutStyle = computed(() => {
  if (!props.pending.length) return { background: "#edf1f6" };
  let cursor = 0;
  const stops = requestTypes.value.map((item) => { const start = cursor; cursor += item.count / props.pending.length * 100; return `${item.color} ${start}% ${cursor}%`; });
  return { background: `conic-gradient(${stops.join(",")})` };
});

const longestWait = computed(() => {
  if (!props.pending.length) return "0 分钟";
  const end = props.overview?.generated_at ? new Date(props.overview.generated_at).getTime() : Date.now();
  const minutes = Math.max(...props.pending.map((item) => Math.max(0, Math.floor((end - new Date(item.created_at).getTime()) / 60000))));
  return minutes < 60 ? `${minutes} 分钟` : `${Math.floor(minutes / 60)} 小时 ${minutes % 60} 分`;
});
</script>

<template>
  <aside class="aftersale-insight-sidebar">
    <section class="panel aftersale-health-panel">
      <header><h2>服务健康概览 <CircleHelp :size="12" /></h2><span>{{ online ? "在线" : "离线" }}</span></header>
      <div class="aftersale-health-radar">
        <svg viewBox="0 0 320 220" role="img" aria-label="售后服务健康雷达图">
          <polygon v-for="level in [0.25, 0.5, 0.75, 1]" :key="level" :points="polygon(level)" class="aftersale-radar-grid" />
          <line v-for="(_, index) in radarAxes" :key="index" x1="160" y1="108" :x2="point(index, 1).x" :y2="point(index, 1).y" class="aftersale-radar-axis" />
          <polygon :points="radarValue" class="aftersale-radar-value" />
          <g v-for="label in labelPoints" :key="label.label"><text :x="label.x" :y="label.y" text-anchor="middle" class="aftersale-radar-label">{{ label.label }}</text><text :x="label.x" :y="label.y + 12" text-anchor="middle" class="aftersale-radar-number">{{ label.value }}</text></g>
        </svg>
      </div>
    </section>

    <section class="panel aftersale-type-panel">
      <header><h2>当前请求类型分布</h2><span>实时</span></header>
      <div>
        <div class="aftersale-type-donut" :style="donutStyle"><span><strong>{{ pending.length }}</strong>总量</span></div>
        <ul><li v-for="item in requestTypes" :key="item.label"><i :style="{ background: item.color }" /><span>{{ item.label }}</span><strong>{{ item.count }}</strong></li><li v-if="!requestTypes.length" class="empty">暂无请求</li></ul>
      </div>
    </section>

    <section class="panel aftersale-efficiency-panel">
      <header><h2>人工介入状态</h2><span>当前</span></header>
      <div><article><span>待处理量</span><strong>{{ pending.length }}</strong><small>条</small></article><article><span>最长等待</span><strong>{{ longestWait }}</strong></article><article><span>售后能力</span><strong>{{ aftersaleReady ? "已注册" : "未注册" }}</strong></article></div>
    </section>
  </aside>
</template>
