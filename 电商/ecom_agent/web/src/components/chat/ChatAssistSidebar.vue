<script setup lang="ts">
import { type Component } from "vue";
import {
  Bot,
  ClipboardList,
  Headphones,
  MessageSquareText,
  RefreshCw,
  ShieldCheck,
  ShoppingCart,
} from "lucide-vue-next";

import type { AgentItem } from "@/types";

defineProps<{ agents: readonly AgentItem[]; loading: boolean }>();

const emit = defineEmits<{
  prompt: [value: string];
  refresh: [];
}>();

const iconMap: Record<string, Component> = {
  guide: ShoppingCart,
  order_query: ClipboardList,
  aftersale: Headphones,
  risk_control: ShieldCheck,
  sync: RefreshCw,
};

const knowledgePrompts = [
  "如何查询 Amazon 订单物流状态？",
  "TikTok 订单延迟发货如何处理？",
  "平台发货时效规则说明",
];

const quickPrompts = ["查询订单状态", "咨询退换货政策", "运行数据对账"];
</script>

<template>
  <aside class="chat-assist-sidebar">
    <section class="panel available-agent-panel">
      <header class="panel-header"><h2>可用 Agent</h2><button type="button" :disabled="loading" @click="emit('refresh')"><RefreshCw :size="13" :class="{ spin: loading }" />刷新</button></header>
      <div class="available-agent-list">
        <article v-for="agent in agents" :key="agent.id">
          <span><component :is="iconMap[agent.id] ?? Bot" :size="17" /></span>
          <div><strong>{{ agent.name }}</strong><p>{{ agent.description }}</p></div>
          <em><i></i>已注册</em>
        </article>
      </div>
    </section>

    <section class="panel knowledge-prompt-panel">
      <header class="panel-header"><h2>知识提示</h2></header>
      <div class="knowledge-prompt-list">
        <button v-for="prompt in knowledgePrompts" :key="prompt" type="button" @click="emit('prompt', prompt)"><MessageSquareText :size="13" />{{ prompt }}</button>
      </div>
    </section>

    <section class="panel quick-prompt-panel">
      <header class="panel-header"><h2>快捷操作</h2></header>
      <div class="quick-prompt-list">
        <button v-for="prompt in quickPrompts" :key="prompt" type="button" @click="emit('prompt', prompt)">{{ prompt }}</button>
      </div>
    </section>
  </aside>
</template>
