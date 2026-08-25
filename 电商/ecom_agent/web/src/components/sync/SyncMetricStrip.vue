<script setup lang="ts">
import { computed, type Component } from "vue";
import { Activity, CloudDownload, Database, Layers3 } from "lucide-vue-next";

import type { DashboardOverview, SyncTask } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

type SyncMetric = { label: string; value: string; detail: string; icon: Component; tone: string };

const props = defineProps<{ overview?: DashboardOverview | null; tasks: readonly SyncTask[] }>();

const items = computed<SyncMetric[]>(() => {
  const platformCount = new Set(props.tasks.map((item) => item.platform)).size;
  const lastSync = props.overview?.metrics.last_sync_at;
  return [
    { label: "最近记录", value: formatNumber(props.tasks.length, 0), detail: "当前接口返回", icon: CloudDownload, tone: "blue" },
    { label: "涉及平台", value: formatNumber(platformCount, 0), detail: "按当前记录去重", icon: Layers3, tone: "violet" },
    { label: "最后同步", value: lastSync ? formatDateTime(lastSync) : "暂无记录", detail: "最近落库时间", icon: Database, tone: "green" },
    { label: "今日同步量", value: formatNumber(props.overview?.metrics.today_orders ?? 0, 0), detail: "当前已同步订单", icon: Activity, tone: "blue" },
  ];
});
</script>

<template>
  <section class="sync-reference-metrics" aria-label="同步指标">
    <article v-for="item in items" :key="item.label" class="sync-reference-metric">
      <span class="sync-reference-metric-icon" :class="item.tone"><component :is="item.icon" :size="23" :stroke-width="1.8" /></span>
      <div><strong>{{ item.label }}</strong><small>{{ item.detail }}</small></div>
      <b>{{ item.value }}</b>
    </article>
  </section>
</template>
