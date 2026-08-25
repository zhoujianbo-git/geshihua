<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { ChevronRight, Headphones, RefreshCw, ShieldAlert, TriangleAlert } from "lucide-vue-next";

import type { Intervention, SyncTask } from "@/types";
import { formatDateTime, taskTone } from "@/utils/format";

const props = defineProps<{
  syncTasks: readonly SyncTask[];
  differenceTasks: readonly SyncTask[];
  pending: readonly Intervention[];
}>();

const router = useRouter();
const recentTasks = computed(() => props.syncTasks.slice(0, 4));
const topDifferences = computed(() => props.differenceTasks.slice(0, 3));

function openTask(task: SyncTask): void {
  router.push({ name: task.data_type === "对账差异" ? "reconcile" : "sync" });
}
</script>

<template>
  <section class="dashboard-operation-grid">
    <section class="panel operation-panel realtime-panel">
      <header class="panel-header">
        <h2>实时同步任务</h2>
        <button type="button" class="panel-link button-link" @click="router.push({ name: 'sync' })">查看全部<ChevronRight :size="13" /></button>
      </header>
      <div v-if="recentTasks.length" class="operation-list sync-operation-list">
        <button v-for="(task, index) in recentTasks" :key="`${task.platform}-${task.updated_at}-${index}`" type="button" @click="openTask(task)">
          <span class="operation-symbol" :class="taskTone(task.status)"><RefreshCw :size="15" /></span>
          <span class="operation-main"><strong>{{ task.platform || "未知平台" }}</strong><small>{{ task.data_type }}</small></span>
          <span class="compact-status" :class="taskTone(task.status)">{{ task.status }}</span>
          <time>{{ formatDateTime(task.updated_at) }}</time>
        </button>
      </div>
      <div v-else class="dashboard-empty">暂无同步任务</div>
    </section>

    <section class="panel operation-panel priority-panel">
      <header class="panel-header">
        <h2>高优先级提醒</h2>
        <button type="button" class="panel-link button-link" @click="router.push({ name: 'risk' })">查看全部<ChevronRight :size="13" /></button>
      </header>
      <div v-if="topDifferences.length" class="operation-list alert-operation-list">
        <button v-for="(task, index) in topDifferences" :key="`${task.platform}-${task.result}-${index}`" type="button" @click="openTask(task)">
          <span class="operation-symbol danger"><TriangleAlert :size="15" /></span>
          <span class="operation-main"><strong>{{ task.platform }} 对账异常</strong><small>{{ task.result ?? task.data_type }}</small></span>
          <time>{{ formatDateTime(task.updated_at) }}</time>
          <span class="operation-link">去处理<ChevronRight :size="12" /></span>
        </button>
      </div>
      <div v-else class="dashboard-empty calm"><ShieldAlert :size="21" />暂无高优先级提醒</div>
    </section>

    <section class="panel operation-panel approval-panel">
      <header class="panel-header">
        <h2>待审批 / 异常处理</h2>
        <button type="button" class="panel-link button-link" @click="router.push({ name: 'aftersale' })">查看全部<ChevronRight :size="13" /></button>
      </header>
      <div v-if="pending.length" class="operation-list approval-operation-list">
        <button v-for="item in pending.slice(0, 3)" :key="item.id" type="button" @click="router.push({ name: 'aftersale' })">
          <span class="operation-symbol blue"><Headphones :size="15" /></span>
          <span class="operation-main"><strong>{{ item.reason }}</strong><small>编号：{{ item.id }}</small></span>
          <span class="priority-chip">待处理</span>
        </button>
      </div>
      <div v-else class="dashboard-empty calm"><ShieldAlert :size="21" />暂无待审批任务</div>
    </section>
  </section>
</template>
