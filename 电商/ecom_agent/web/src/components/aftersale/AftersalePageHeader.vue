<script setup lang="ts">
import { Clock3, RefreshCw } from "lucide-vue-next";

import { formatDateTime } from "@/utils/format";

defineProps<{
  loading: boolean;
  startDate: string;
  endDate: string;
  generatedAt?: string;
}>();

defineEmits<{
  refresh: [];
  "update:start-date": [value: string];
  "update:end-date": [value: string];
}>();
</script>

<template>
  <header class="aftersale-reference-heading">
    <div>
      <h1>售后工单</h1>
      <p>智能识别售后请求，衔接业务 Agent 与人工审批</p>
      <span><Clock3 :size="11" />数据更新于 {{ formatDateTime(generatedAt) }}</span>
    </div>
    <div class="aftersale-header-actions">
      <label>数据时间</label>
      <div class="aftersale-date-range">
        <input :value="startDate" type="date" aria-label="开始日期" @change="$emit('update:start-date', ($event.target as HTMLInputElement).value)" />
        <span>→</span>
        <input :value="endDate" type="date" aria-label="结束日期" @change="$emit('update:end-date', ($event.target as HTMLInputElement).value)" />
      </div>
      <button type="button" :disabled="loading" @click="$emit('refresh')"><RefreshCw :size="14" :class="{ spin: loading }" /><span>刷新数据</span></button>
    </div>
  </header>
</template>
