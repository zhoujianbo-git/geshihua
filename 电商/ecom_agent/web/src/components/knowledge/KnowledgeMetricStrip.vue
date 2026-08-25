<script setup lang="ts">
import { computed } from "vue";
import { BookOpen, Bot, Boxes, FileStack } from "lucide-vue-next";

import type { AgentItem } from "@/types";
import type { KnowledgeDocument } from "./model";

const props = defineProps<{ documents: readonly KnowledgeDocument[]; agents: readonly AgentItem[] }>();
const consumers = computed(() => props.agents.filter((agent) => ["guide", "aftersale"].includes(agent.id)));
const chunks = computed(() => props.documents.reduce((sum, document) => sum + document.chunks, 0));
const items = computed(() => [
  { label: "知识文档", value: props.documents.length, detail: "storage/knowledge_files", icon: FileStack, tone: "blue" },
  { label: "索引片段", value: chunks.value, detail: "DocLoader 实际切分结果", icon: Boxes, tone: "green" },
  { label: "RAG 处理阶段", value: 4, detail: "预处理、召回、重排与组装", icon: BookOpen, tone: "orange" },
  { label: "知识消费者", value: consumers.value.length, detail: consumers.value.map((agent) => agent.name).join("、") || "暂无注册 Agent", icon: Bot, tone: "violet" },
]);
</script>

<template>
  <section class="knowledge-metric-grid" aria-label="知识库指标">
    <article v-for="item in items" :key="item.label" class="knowledge-metric-card" :class="item.tone">
      <div><strong>{{ item.label }}</strong><b>{{ item.value }}</b><small>{{ item.detail }}</small></div>
      <span><component :is="item.icon" :size="27" :stroke-width="1.8" /></span>
      <i class="knowledge-current-indicator" aria-hidden="true"><b /></i>
    </article>
  </section>
</template>
