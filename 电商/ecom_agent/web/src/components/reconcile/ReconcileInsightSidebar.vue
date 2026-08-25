<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronRight, CircleHelp, X } from "lucide-vue-next";

import type { SyncTask } from "@/types";
import { formatNumber } from "@/utils/format";

const props = defineProps<{ tasks: readonly SyncTask[]; highSeverity: number }>();
const showRuleSource = ref(false);

const diffLabels: Record<string, string> = {
  missing_payment: "缺失支付",
  extra_payment: "额外支付",
  low_roas: "ROAS 异常",
};

function count(result: string): number {
  return props.tasks.filter((task) => task.result === result).length;
}

const radarAxes = computed(() => [
  { label: "缺失支付", value: count("missing_payment") },
  { label: "额外支付", value: count("extra_payment") },
  { label: "ROAS 异常", value: count("low_roas") },
  { label: "待人工复核", value: props.highSeverity },
  { label: "最近差异", value: props.tasks.length },
]);
const radarMax = computed(() => Math.max(1, ...radarAxes.value.map((axis) => axis.value)));

function polarPoint(index: number, ratio: number, radius = 72): { x: number; y: number } {
  const angle = (-90 + index * 72) * Math.PI / 180;
  return { x: 160 + Math.cos(angle) * radius * ratio, y: 112 + Math.sin(angle) * radius * ratio };
}

function polygon(ratio: number): string {
  return radarAxes.value.map((_, index) => {
    const point = polarPoint(index, ratio);
    return `${point.x.toFixed(1)},${point.y.toFixed(1)}`;
  }).join(" ");
}

const radarPolygon = computed(() => radarAxes.value.map((axis, index) => {
  const point = polarPoint(index, axis.value / radarMax.value);
  return `${point.x.toFixed(1)},${point.y.toFixed(1)}`;
}).join(" "));

const labelPoints = computed(() => radarAxes.value.map((axis, index) => ({ ...axis, ...polarPoint(index, 1, 104) })));

function platformLabel(value: string): string {
  return ({ tiktok: "TikTok Shop", amazon: "Amazon", google_ads: "Google Ads", erp: "ERP 系统" } as Record<string, string>)[value.toLowerCase()] ?? value;
}

const hotspots = computed(() => {
  const grouped = new Map<string, { label: string; count: number; tone: string }>();
  const tones = ["red", "orange", "amber", "blue", "violet"];
  props.tasks.forEach((task) => {
    const key = `${task.platform}:${task.result ?? "unknown"}`;
    const current = grouped.get(key);
    if (current) current.count += 1;
    else grouped.set(key, {
      label: `${platformLabel(task.platform)} · ${diffLabels[task.result ?? ""] ?? "未分类"}`,
      count: 1,
      tone: tones[grouped.size % tones.length],
    });
  });
  return [...grouped.values()].sort((a, b) => b.count - a.count).slice(0, 5);
});
const hotspotMax = computed(() => Math.max(1, ...hotspots.value.map((item) => item.count)));

const recognizedCount = computed(() => props.tasks.filter((task) => diffLabels[task.result ?? ""]).length);
const unknownCount = computed(() => props.tasks.length - recognizedCount.value);
const ruleRows = computed(() => [
  { label: "已命中规则", value: recognizedCount.value, ratio: props.tasks.length ? recognizedCount.value / props.tasks.length * 100 : 0, tone: "green" },
  { label: "待人工复核", value: props.highSeverity, ratio: props.tasks.length ? Math.min(100, props.highSeverity / props.tasks.length * 100) : 0, tone: "orange" },
  { label: "未归类差异", value: unknownCount.value, ratio: props.tasks.length ? unknownCount.value / props.tasks.length * 100 : 0, tone: "red" },
]);
</script>

<template>
  <aside class="reconcile-insight-sidebar">
    <section class="panel reconcile-radar-panel">
      <header><h2>异常雷达 <CircleHelp :size="12" /></h2><span>最近记录</span></header>
      <div class="reconcile-radar-chart">
        <svg viewBox="0 0 320 228" role="img" aria-label="异常类型雷达图">
          <polygon v-for="level in [0.25, 0.5, 0.75, 1]" :key="level" :points="polygon(level)" class="radar-grid" />
          <line v-for="(_, index) in radarAxes" :key="`axis-${index}`" x1="160" y1="112" :x2="polarPoint(index, 1).x" :y2="polarPoint(index, 1).y" class="radar-axis" />
          <polygon :points="radarPolygon" class="radar-value" />
          <circle v-for="(_, index) in radarAxes" :key="`dot-${index}`" :cx="polarPoint(index, radarAxes[index].value / radarMax).x" :cy="polarPoint(index, radarAxes[index].value / radarMax).y" r="2.5" class="radar-dot" />
          <g v-for="label in labelPoints" :key="label.label">
            <text :x="label.x" :y="label.y" text-anchor="middle" class="radar-label">{{ label.label }}</text>
            <text :x="label.x" :y="label.y + 13" text-anchor="middle" class="radar-number">{{ label.value }}</text>
          </g>
        </svg>
      </div>
      <footer><i />当前最近记录</footer>
    </section>

    <section class="panel reconcile-hotspot-panel">
      <header><h2>风险热点 Top 5 <CircleHelp :size="12" /></h2><span>记录数</span></header>
      <div class="reconcile-hotspot-list">
        <article v-for="item in hotspots" :key="item.label" :class="item.tone">
          <span><i />{{ item.label }}</span>
          <div><b :style="{ width: `${item.count / hotspotMax * 100}%` }" /></div>
          <strong>{{ item.count }}</strong>
        </article>
        <p v-if="hotspots.length === 0">暂无风险热点</p>
      </div>
    </section>

    <section class="panel reconcile-rule-hit-panel">
      <header><h2>规则命中概览 <CircleHelp :size="12" /></h2></header>
      <div>
        <article v-for="row in ruleRows" :key="row.label" :class="row.tone">
          <span><i />{{ row.label }}</span><strong>{{ row.value }} 条</strong><div><b :style="{ width: `${row.ratio}%` }" /></div><em>{{ formatNumber(row.ratio, 1) }}%</em>
        </article>
      </div>
      <button type="button" @click="showRuleSource = true">规则数据来自最近对账记录 <ChevronRight :size="11" /></button>
    </section>

    <div v-if="showRuleSource" class="reconcile-detail-backdrop" @click.self="showRuleSource = false">
      <article class="reconcile-detail-card reconcile-rule-source-card">
        <header>
          <h3>规则数据说明</h3>
          <button type="button" aria-label="关闭" @click="showRuleSource = false"><X :size="16" /></button>
        </header>
        <p>当前统计仅使用控制台同步任务接口返回的最近对账差异记录，不补造金额、趋势或历史数据。</p>
        <dl>
          <div><dt>当前范围</dt><dd>{{ tasks.length }} 条最近记录</dd></div>
          <div><dt>已命中规则</dt><dd>{{ recognizedCount }} 条</dd></div>
          <div><dt>未归类记录</dt><dd>{{ unknownCount }} 条</dd></div>
        </dl>
      </article>
    </div>
  </aside>
</template>
