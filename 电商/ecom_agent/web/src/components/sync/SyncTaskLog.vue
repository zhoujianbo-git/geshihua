<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { ChevronRight, Database, Download, X } from "lucide-vue-next";

import type { SyncTask } from "@/types";
import { formatDateTime, taskTone } from "@/utils/format";

const props = defineProps<{ tasks: readonly SyncTask[] }>();
const router = useRouter();
const platform = ref("");
const status = ref("");
const dataType = ref("");
const dateFilter = ref("");
const activeTask = ref<SyncTask | null>(null);

const platforms = computed(() => [...new Set(props.tasks.map((item) => item.platform))]);
const statuses = computed(() => [...new Set(props.tasks.map((item) => item.status))]);
const dataTypes = computed(() => [...new Set(props.tasks.map((item) => item.data_type))]);
const rows = computed(() => props.tasks.filter((item) => {
  if (platform.value && item.platform !== platform.value) return false;
  if (status.value && item.status !== status.value) return false;
  if (dataType.value && item.data_type !== dataType.value) return false;
  if (dateFilter.value && !item.updated_at) return false;
  if (dateFilter.value && item.updated_at) {
    const itemDate = new Date(item.updated_at);
    if (!Number.isNaN(itemDate.getTime()) && itemDate.toISOString().slice(0, 10) !== dateFilter.value) return false;
  }
  return true;
}));

function openTask(task: SyncTask): void {
  activeTask.value = task;
}

function exportLog(): void {
  const csvRows = [
    ["平台", "任务类型", "状态", "对账结果", "更新时间"],
    ...rows.value.map((item) => [item.platform, item.data_type, item.status, item.result ?? "", item.updated_at ?? ""]),
  ];
  const csv = csvRows.map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(",")).join("\n");
  const url = URL.createObjectURL(new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "sync-task-log.csv";
  link.click();
  URL.revokeObjectURL(url);
}
</script>

<template>
  <section class="panel sync-task-log-panel">
    <header class="panel-header"><h2>同步任务日志</h2><button type="button" class="sync-export-button" :disabled="!rows.length" @click="exportLog"><Download :size="13" />导出日志</button></header>
    <div class="sync-log-filters">
      <select v-model="platform" aria-label="筛选平台"><option value="">全部平台</option><option v-for="item in platforms" :key="item">{{ item }}</option></select>
      <select v-model="status" aria-label="筛选状态"><option value="">全部状态</option><option v-for="item in statuses" :key="item">{{ item }}</option></select>
      <select v-model="dataType" aria-label="筛选任务类型"><option value="">任务类型</option><option v-for="item in dataTypes" :key="item">{{ item }}</option></select>
      <input v-model="dateFilter" type="date" aria-label="筛选日期" />
    </div>
    <div class="sync-log-table-wrap">
      <table class="sync-log-table">
        <thead><tr><th>平台</th><th>任务类型</th><th>状态</th><th>对账结果</th><th>更新时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="(task, index) in rows" :key="`${task.platform}-${task.updated_at}-${index}`">
            <td><span class="sync-platform-cell"><i><Database :size="12" /></i>{{ task.platform }}</span></td>
            <td>{{ task.data_type }}</td>
            <td><span class="sync-log-status" :class="taskTone(task.status)"><i></i>{{ task.status }}</span></td>
            <td :class="{ 'danger-text': task.data_type === '对账差异' }">{{ task.result ?? "—" }}</td>
            <td>{{ formatDateTime(task.updated_at) }}</td>
            <td><button type="button" @click="openTask(task)">查看详情<ChevronRight :size="12" /></button></td>
          </tr>
          <tr v-if="!rows.length"><td colspan="6" class="sync-log-empty">当前筛选条件下暂无记录</td></tr>
        </tbody>
      </table>
    </div>
    <footer>共 {{ rows.length }} 条记录</footer>

    <div v-if="activeTask" class="sync-detail-backdrop" role="presentation" @click.self="activeTask = null">
      <section class="sync-detail-card" role="dialog" aria-modal="true" aria-label="同步任务详情">
        <header><div><h3>同步任务详情</h3><p>{{ activeTask.platform }} · {{ activeTask.data_type }}</p></div><button type="button" aria-label="关闭" @click="activeTask = null"><X :size="18" /></button></header>
        <dl>
          <div><dt>平台</dt><dd>{{ activeTask.platform }}</dd></div>
          <div><dt>任务类型</dt><dd>{{ activeTask.data_type }}</dd></div>
          <div><dt>处理状态</dt><dd>{{ activeTask.status }}</dd></div>
          <div><dt>对账结果</dt><dd>{{ activeTask.result ?? "无差异结果" }}</dd></div>
          <div><dt>更新时间</dt><dd>{{ formatDateTime(activeTask.updated_at) }}</dd></div>
        </dl>
        <footer>
          <button type="button" @click="activeTask = null">关闭</button>
          <button v-if="activeTask.data_type === '对账差异'" class="primary" type="button" @click="router.push({ name: 'reconcile' })">前往对账中心</button>
        </footer>
      </section>
    </div>
  </section>
</template>
