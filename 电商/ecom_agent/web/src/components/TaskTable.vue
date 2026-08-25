<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronRight, Database, X } from "lucide-vue-next";

import type { SyncTask } from "@/types";
import { formatDateTime, taskTone } from "@/utils/format";

const props = withDefaults(
  defineProps<{
    tasks: readonly SyncTask[];
    limit?: number;
    emptyText?: string;
  }>(),
  { limit: 0, emptyText: "暂无同步或对账记录" },
);

const rows = computed(() => (props.limit ? props.tasks.slice(0, props.limit) : props.tasks));
const selectedTask = ref<SyncTask | null>(null);
</script>

<template>
  <div class="task-table-wrap">
    <table class="task-table">
      <thead>
        <tr>
          <th>平台</th>
          <th>数据类型</th>
          <th>状态</th>
          <th>对账结果</th>
          <th>更新时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(task, index) in rows" :key="`${task.platform}-${task.data_type}-${task.updated_at}-${index}`">
          <td>
            <span class="platform-cell"><span class="platform-icon"><Database :size="14" /></span>{{ task.platform }}</span>
          </td>
          <td>{{ task.data_type }}</td>
          <td><span class="task-status" :class="taskTone(task.status)"><i></i>{{ task.status }}</span></td>
          <td :class="{ 'danger-text': task.data_type === '对账差异' }">{{ task.result ?? "—" }}</td>
          <td>{{ formatDateTime(task.updated_at) }}</td>
          <td>
            <button class="table-action" type="button" @click="selectedTask = task">查看详情<ChevronRight :size="13" /></button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td colspan="6" class="empty-cell">{{ emptyText }}</td>
        </tr>
      </tbody>
    </table>

    <div v-if="selectedTask" class="reconcile-detail-backdrop" @click.self="selectedTask = null">
      <article class="reconcile-detail-card">
        <header><h3>风险记录详情</h3><button type="button" aria-label="关闭" @click="selectedTask = null"><X :size="16" /></button></header>
        <dl>
          <div><dt>平台</dt><dd>{{ selectedTask.platform }}</dd></div>
          <div><dt>数据类型</dt><dd>{{ selectedTask.data_type }}</dd></div>
          <div><dt>状态</dt><dd>{{ selectedTask.status }}</dd></div>
          <div><dt>对账结果</dt><dd>{{ selectedTask.result ?? "暂无结果" }}</dd></div>
          <div><dt>业务标识</dt><dd>{{ selectedTask.reference_id ?? "—" }}</dd></div>
          <div><dt>严重级别</dt><dd>{{ selectedTask.severity ?? "—" }}</dd></div>
          <div><dt>规则</dt><dd>{{ selectedTask.rule ?? "—" }}</dd></div>
          <div><dt>预期 / 实际</dt><dd>{{ selectedTask.expected ?? "—" }} / {{ selectedTask.actual ?? "—" }}</dd></div>
          <div><dt>详细说明</dt><dd>{{ selectedTask.detail || "—" }}</dd></div>
          <div><dt>更新时间</dt><dd>{{ formatDateTime(selectedTask.updated_at) }}</dd></div>
        </dl>
      </article>
    </div>
  </div>
</template>
