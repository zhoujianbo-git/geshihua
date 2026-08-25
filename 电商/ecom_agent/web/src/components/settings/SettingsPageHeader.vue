<script setup lang="ts">
import { Download, RefreshCw, Wrench } from "lucide-vue-next";

defineProps<{ loading: boolean }>();

const emit = defineEmits<{
  refresh: [];
  export: [];
  maintenance: [];
}>();
</script>

<template>
  <header class="settings-reference-heading">
    <div>
      <div class="settings-title-line">
        <h1>设置</h1>
        <span></span>
        <strong>运行与配置总览</strong>
      </div>
      <p>集中管理服务配置、集成接入、访问控制与运行监控，保障 Agent 服务稳定运行。</p>
    </div>
    <div class="settings-heading-actions">
      <button type="button" :disabled="loading" @click="emit('refresh')">
        <RefreshCw :size="14" :class="{ spin: loading }" />刷新状态
      </button>
      <button type="button" @click="emit('export')"><Download :size="14" />导出配置</button>
      <button class="primary" type="button" @click="emit('maintenance')">
        <Wrench :size="14" />系统维护
      </button>
    </div>
  </header>
</template>
