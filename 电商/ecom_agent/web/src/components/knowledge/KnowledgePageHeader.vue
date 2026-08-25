<script setup lang="ts">
import { FilePlus2, RefreshCw, Upload } from "lucide-vue-next";

defineProps<{ loading: boolean }>();
defineEmits<{ refresh: []; import: []; create: [] }>();
</script>

<template>
  <header class="knowledge-reference-heading">
    <div><h1>知识库</h1><p>统一管理项目知识资产，支撑业务 Agent 检索与回答</p></div>
    <div class="knowledge-heading-actions">
      <button type="button" :disabled="loading" @click="$emit('import')"><Upload :size="14" />导入文档</button>
      <button type="button" :disabled="loading" @click="$emit('create')"><FilePlus2 :size="14" />新建文档</button>
      <button class="primary" type="button" :disabled="loading" @click="$emit('refresh')"><RefreshCw :size="14" :class="{ spin: loading }" />同步数据</button>
    </div>
  </header>
</template>
