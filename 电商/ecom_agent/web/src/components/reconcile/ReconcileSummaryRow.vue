<script setup lang="ts">
import { computed } from "vue";
import { ClipboardCheck, Clock3, ShieldCheck } from "lucide-vue-next";

import type { DashboardOverview, SyncTask } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

const props = defineProps<{ tasks: readonly SyncTask[]; overview?: DashboardOverview | null }>();

const colors = ["#2f6feb", "#34b8d4", "#ffad2f", "#f06b62"];
const types = computed(() => [
  { label: "缺失支付记录", count: props.tasks.filter((task) => task.result === "missing_payment").length, color: colors[0] },
  { label: "额外支付差异", count: props.tasks.filter((task) => task.result === "extra_payment").length, color: colors[1] },
  { label: "ROAS 低异常", count: props.tasks.filter((task) => task.result === "low_roas").length, color: colors[2] },
  { label: "其他差异", count: props.tasks.filter((task) => !["missing_payment", "extra_payment", "low_roas"].includes(task.result ?? "")).length, color: colors[3] },
]);
const total = computed(() => types.value.reduce((sum, item) => sum + item.count, 0));
const recognized = computed(() => total.value - types.value[3].count);
const coverage = computed(() => total.value ? recognized.value / total.value * 100 : 0);
const donutStyle = computed(() => {
  if (!total.value) return { background: "#edf1f6" };
  let cursor = 0;
  const stops = types.value.map((item) => {
    const start = cursor;
    cursor += item.count / total.value * 100;
    return `${item.color} ${start}% ${cursor}%`;
  });
  return { background: `conic-gradient(${stops.join(",")})` };
});
</script>

<template>
  <section class="reconcile-summary-grid">
    <section class="panel reconcile-strategy-panel">
      <header><h2>自动处理策略</h2><span>最近记录</span></header>
      <div class="reconcile-strategy-values">
        <article><span>已归类处理</span><strong>{{ recognized }} <small>条</small></strong><em><ClipboardCheck :size="12" />最近对账记录</em></article>
        <article><span>待人工复核</span><strong>{{ overview?.metrics.high_severity_diffs ?? 0 }} <small>条</small></strong><em><Clock3 :size="12" />当前累计</em></article>
        <article><span>规则覆盖率</span><strong>{{ formatNumber(coverage, 1) }}<small>%</small></strong><em><ShieldCheck :size="12" />已归类占比</em></article>
      </div>
    </section>

    <section class="panel reconcile-distribution-panel">
      <header><h2>差异类型分布</h2><span>最近记录</span></header>
      <div>
        <div class="reconcile-donut" :style="donutStyle"><span><strong>{{ total }}</strong>总差异</span></div>
        <ul><li v-for="item in types" :key="item.label"><i :style="{ background: item.color }" /><span>{{ item.label }}</span><strong>{{ total ? formatNumber(item.count / total * 100, 1) : 0 }}%</strong><em>({{ item.count }})</em></li></ul>
      </div>
    </section>

    <section class="panel reconcile-review-panel">
      <header><h2>最近复核请求</h2><span>共 {{ overview?.pending_interventions.length ?? 0 }} 条</span></header>
      <div class="reconcile-review-list">
        <article v-for="item in overview?.pending_interventions ?? []" :key="item.id">
          <span><ShieldCheck :size="15" /></span>
          <div><strong>{{ item.reason }}</strong><p>线程 {{ item.thread_id }}</p></div>
          <em>待处理</em>
          <time>{{ formatDateTime(item.created_at) }}</time>
        </article>
        <p v-if="!(overview?.pending_interventions.length)">暂无待处理人工复核请求</p>
      </div>
    </section>
  </section>
</template>
