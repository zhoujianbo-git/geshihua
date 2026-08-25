<script setup lang="ts">
import { RefreshCw } from "lucide-vue-next";

defineProps<{ loading: boolean }>();
const emit = defineEmits<{ refresh: [] }>();
</script>

<template>
  <header class="sync-reference-heading">
    <div>
      <div class="sync-reference-title-row"><h1>数据同步</h1></div>
      <p>查看多平台采集、落库与回调状态，监控同步流程与数据质量</p>
    </div>
    <button type="button" :disabled="loading" @click="emit('refresh')"><RefreshCw :size="15" :class="{ spin: loading }" />刷新状态</button>
  </header>
</template>
