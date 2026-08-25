<script setup lang="ts">
import { computed, ref } from "vue";
import { Bot, CheckCircle2, Database, Route, Search, Sparkles } from "lucide-vue-next";

import type { AgentItem } from "@/types";
import type { KnowledgeDocument } from "./model";
import { RAG_STAGES } from "./model";

const props = defineProps<{ documents: readonly KnowledgeDocument[]; agents: readonly AgentItem[]; online: boolean }>();
const activeAgent = ref("guide");
const consumers = computed(() => props.agents.filter((agent) => ["guide", "aftersale"].includes(agent.id)));
const currentAgent = computed(() => props.agents.find((agent) => agent.id === activeAgent.value));
const topics = computed(() => activeAgent.value === "guide"
  ? ["配送范围和发货时效", "账户注册与支付方式", "订单地址修改"]
  : ["七天无理由退货", "质量问题退换货", "退款到账时间"]);
const stageIcons = [Search, Database, Route, Sparkles];
</script>

<template>
  <aside class="knowledge-insight-sidebar">
    <section class="panel knowledge-rag-panel">
      <header><h2>RAG 运行洞察</h2><span :class="{ offline: !online }">{{ online ? "服务在线" : "服务离线" }}</span></header>
      <div class="knowledge-rag-metrics"><article><span>知识文档</span><strong>{{ documents.length }}</strong><small>个文件</small></article><article><span>索引片段</span><strong>{{ documents.reduce((sum, item) => sum + item.chunks, 0) }}</strong><small>当前加载</small></article><article><span>处理阶段</span><strong>{{ RAG_STAGES.length }}</strong><small>完整链路</small></article><article><span>消费 Agent</span><strong>{{ consumers.length }}</strong><small>已注册</small></article></div>
      <div class="knowledge-rag-stages"><h3>RAG 处理链路</h3><article v-for="(stage, index) in RAG_STAGES" :key="stage.name"><span><component :is="stageIcons[index]" :size="14" /></span><div><strong>{{ stage.name }}</strong><p>{{ stage.description }}</p></div><em><CheckCircle2 :size="12" />已实现</em></article></div>
    </section>

    <section class="panel knowledge-agent-panel">
      <nav><button v-for="agent in consumers" :key="agent.id" type="button" :class="{ active: activeAgent === agent.id }" @click="activeAgent = agent.id">{{ agent.name }}</button></nav>
      <div><header><span><Bot :size="15" /></span><div><strong>{{ currentAgent?.name ?? "知识消费者" }}</strong><p>{{ currentAgent?.description ?? "暂无 Agent 描述" }}</p></div></header><h3>可回答主题</h3><ol><li v-for="(topic, index) in topics" :key="topic"><b>{{ index + 1 }}</b><span>{{ topic }}</span></li></ol></div>
    </section>
  </aside>
</template>
