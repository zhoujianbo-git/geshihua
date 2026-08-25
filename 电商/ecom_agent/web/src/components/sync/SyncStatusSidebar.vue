<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { ChevronRight, Database } from "lucide-vue-next";

import type { DashboardOverview, SourceStatus, SyncTask } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

const props = defineProps<{
  overview?: DashboardOverview | null;
  tasks: readonly SyncTask[];
  sources: readonly SourceStatus[];
  online: boolean;
}>();

const router = useRouter();

const differenceCount = computed(() => props.tasks.filter((item) => item.data_type === "对账差异").length);
const normalCount = computed(() => props.tasks.filter((item) => item.data_type !== "对账差异").length);
</script>

<template>
  <aside class="sync-status-sidebar">
    <section class="panel sync-source-panel">
      <header class="panel-header"><h2>数据源</h2><button type="button" @click="router.push({ name: 'settings' })">管理<ChevronRight :size="12" /></button></header>
      <div class="sync-source-list">
        <article v-for="source in sources" :key="source.id">
          <span><Database :size="14" /></span>
          <div><strong>{{ source.name }}</strong><p>{{ source.content }}</p></div>
          <em>{{ source.record_count }} 条</em>
          <time>{{ formatDateTime(source.last_activity_at) }}</time>
        </article>
        <p v-if="!sources.length" class="sync-log-empty">暂无已配置数据源</p>
      </div>
    </section>

    <section class="panel connector-panel">
      <header class="panel-header"><h2>连接器状态</h2><span :class="{ offline: !online }">{{ online ? "服务在线" : "服务离线" }}</span></header>
      <div class="connector-list">
        <article v-for="source in sources" :key="source.id">
          <strong>{{ source.name }} Connector</strong>
          <span :class="{ waiting: source.status !== 'data_available' }"><i></i>{{ source.status_label }}</span>
          <time>{{ source.connector }}</time>
        </article>
      </div>
    </section>

    <section class="panel sync-anomaly-panel">
      <header class="panel-header"><h2>异常概览</h2><span>当前记录</span></header>
      <div class="sync-anomaly-grid">
        <article class="red"><span>差异记录</span><strong>{{ formatNumber(differenceCount, 0) }}</strong><small>最近返回</small></article>
        <article class="orange"><span>高优先级</span><strong>{{ formatNumber(overview?.metrics.high_severity_diffs ?? 0, 0) }}</strong><small>需要复核</small></article>
        <article class="green"><span>正常记录</span><strong>{{ formatNumber(normalCount, 0) }}</strong><small>非差异数据</small></article>
      </div>
      <button class="sync-anomaly-link" type="button" @click="router.push({ name: 'reconcile' })">查看异常详情<ChevronRight :size="12" /></button>
    </section>
  </aside>
</template>
