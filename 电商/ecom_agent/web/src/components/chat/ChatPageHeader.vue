<script setup lang="ts">
import { MessageSquarePlus, Trash2 } from "lucide-vue-next";

defineProps<{ canClear: boolean; busy: boolean }>();

const emit = defineEmits<{
  clear: [];
  create: [];
}>();
</script>

<template>
  <header class="chat-reference-heading">
    <div>
      <div class="chat-reference-title-row"><h1>智能对话</h1></div>
      <p>协同 AI 完成咨询、查询、处理与追踪</p>
    </div>
    <div class="chat-reference-actions">
      <button type="button" :disabled="!canClear || busy" @click="emit('clear')"><Trash2 :size="15" />清空对话</button>
      <button class="primary" type="button" :disabled="busy" @click="emit('create')"><MessageSquarePlus :size="15" />新建会话</button>
    </div>
  </header>
</template>
