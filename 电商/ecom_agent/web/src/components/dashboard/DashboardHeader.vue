<script setup lang="ts">
import { RefreshCw, Settings2 } from "lucide-vue-next";

defineProps<{ loading: boolean }>();

const emit = defineEmits<{
  refresh: [];
  settings: [];
}>();
</script>

<template>
  <header class="dashboard-heading">
    <div>
      <div class="dashboard-title-row">
        <h1>运营全局概览</h1>
      </div>
      <p>AI 驱动的跨境运营指挥中心，实时洞察 · 智能决策 · 高效执行</p>
    </div>
    <div class="dashboard-heading-actions">
      <button type="button" @click="emit('settings')"><Settings2 :size="15" />自定义</button>
      <button type="button" :disabled="loading" aria-label="刷新工作台" @click="emit('refresh')">
        <RefreshCw :size="16" :class="{ spin: loading }" />
      </button>
    </div>
  </header>
</template>
