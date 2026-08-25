<script setup lang="ts">
import { RefreshCw } from "lucide-vue-next";

defineProps<{
  loading: boolean;
  platforms: readonly { value: string; label: string }[];
  selectedPlatform: string;
  selectedRange: string;
}>();

defineEmits<{
  refresh: [];
  "update:platform": [value: string];
  "update:range": [value: string];
}>();
</script>

<template>
  <header class="reconcile-reference-heading">
    <div>
      <h1>对账中心</h1>
      <p>实时发现对账差异，智能识别异常，保障数据准确与资金安全</p>
    </div>
    <div class="reconcile-header-actions">
      <button type="button" :disabled="loading" @click="$emit('refresh')">
        <RefreshCw :size="14" :class="{ spin: loading }" />
        <span>刷新数据</span>
      </button>
      <select :value="selectedPlatform" aria-label="平台范围" @change="$emit('update:platform', ($event.target as HTMLSelectElement).value)">
        <option value="all">全平台</option>
        <option v-for="platform in platforms" :key="platform.value" :value="platform.value">{{ platform.label }}</option>
      </select>
      <select :value="selectedRange" aria-label="时间范围" @change="$emit('update:range', ($event.target as HTMLSelectElement).value)">
        <option value="all">全部时间</option>
        <option value="24h">近 24 小时</option>
        <option value="7d">近 7 天</option>
      </select>
    </div>
  </header>
</template>
