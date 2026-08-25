<script setup lang="ts">
import { computed } from "vue";
import { Bot, FileText } from "lucide-vue-next";

import type { AgentItem } from "@/types";
import type { KnowledgeDocument } from "./model";

const props = defineProps<{ documents: readonly KnowledgeDocument[]; agents: readonly AgentItem[] }>();
const consumers = computed(() => props.agents.filter((agent) => ["guide", "aftersale"].includes(agent.id)));
const totalSize = computed(() => props.documents.reduce((sum, document) => sum + document.size, 0));
const sortedDocuments = computed(() => [...props.documents].sort((a, b) => b.size - a.size));
const firstDocument = computed(() => props.documents[0]);
</script>

<template>
  <section class="panel knowledge-citation-panel">
    <div class="knowledge-consumer-summary"><header><h2>Agent 知识消费</h2><span>当前能力目录</span></header><div><article><strong>{{ consumers.length }}</strong><span>知识消费者</span><small><Bot :size="11" />均已注册</small></article><div class="knowledge-consumer-donut"><span>{{ consumers.length }}</span></div><ul><li v-for="agent in consumers" :key="agent.id"><i />{{ agent.name }}</li></ul></div></div>
    <div class="knowledge-size-list"><header><h2>知识文件规模</h2><span>{{ totalSize }} B</span></header><ol><li v-for="(document, index) in sortedDocuments" :key="document.id"><b>{{ index + 1 }}</b><span>{{ document.title }}</span><em>{{ document.size }} B</em></li></ol></div>
    <div class="knowledge-source-preview"><header><h2>知识来源识别</h2><span>项目内置资料</span></header><div v-if="firstDocument"><p>来源：<strong>{{ firstDocument.fileName }}</strong></p><article><span><FileText :size="14" /></span><div><strong>{{ firstDocument.title }}</strong><p>{{ firstDocument.description }}</p></div><em>{{ firstDocument.chunks }} 个片段</em></article></div></div>
  </section>
</template>
