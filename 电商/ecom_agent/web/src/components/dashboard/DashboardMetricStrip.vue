<script setup lang="ts">
import { computed, type Component } from "vue";
import { BarChart3, CircleDollarSign, ClipboardList, Headphones, TriangleAlert } from "lucide-vue-next";

import type { DashboardOverview } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

type MetricTone = "blue" | "orange" | "red" | "green" | "violet";

type DashboardMetric = {
  label: string;
  value: string;
  detail: string;
  icon: Component;
  tone: MetricTone;
};

const props = defineProps<{ overview?: DashboardOverview | null }>();

const items = computed<DashboardMetric[]>(() => {
  const metrics = props.overview?.metrics;
  const pendingCount = props.overview?.pending_interventions.length ?? 0;
  return [
    {
      label: "今日订单",
      value: metrics ? formatNumber(metrics.today_orders, 0) : "—",
      detail: metrics?.last_sync_at ? `更新于 ${formatDateTime(metrics.last_sync_at)}` : "等待今日同步数据",
      icon: ClipboardList,
      tone: "blue",
    },
    {
      label: "待处理售后",
      value: props.overview ? formatNumber(pendingCount, 0) : "—",
      detail: pendingCount ? "人工介入队列" : "暂无待处理事项",
      icon: Headphones,
      tone: "orange",
    },
    {
      label: "对账异常",
      value: metrics ? formatNumber(metrics.reconcile_diffs, 0) : "—",
      detail: `高优先级 ${metrics?.high_severity_diffs ?? 0} 条`,
      icon: TriangleAlert,
      tone: "red",
    },
    {
      label: "广告 ROAS",
      value: metrics?.roas == null ? "—" : formatNumber(metrics.roas),
      detail: metrics?.ad_spend ? `广告花费 $${formatNumber(metrics.ad_spend)}` : "等待广告数据",
      icon: BarChart3,
      tone: "green",
    },
    {
      label: "平台销售额 (USD)",
      value: metrics ? `$${formatNumber(metrics.today_sales)}` : "—",
      detail: metrics?.today_orders ? "今日已同步订单金额" : "等待今日订单数据",
      icon: CircleDollarSign,
      tone: "violet",
    },
  ];
});
</script>

<template>
  <section class="dashboard-kpi-grid" aria-label="运营指标">
    <article v-for="item in items" :key="item.label" class="dashboard-kpi-card" :class="item.tone">
      <span class="dashboard-kpi-icon"><component :is="item.icon" :size="24" :stroke-width="1.9" /></span>
      <div class="dashboard-kpi-copy">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <small>{{ item.detail }}</small>
      </div>
      <span class="dashboard-kpi-current" title="当前实时值"><i></i><b></b></span>
    </article>
  </section>
</template>
