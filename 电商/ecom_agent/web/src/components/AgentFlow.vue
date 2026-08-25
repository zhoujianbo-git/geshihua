<script setup lang="ts">
import { computed, ref, type Component } from "vue";
import {
  Bot,
  ClipboardList,
  Headphones,
  ListTree,
  Maximize2,
  Minimize2,
  RefreshCw,
  ShieldCheck,
  ShoppingCart,
  Workflow,
} from "lucide-vue-next";

import type { AgentItem } from "@/types";

const props = defineProps<{ agents: readonly AgentItem[] }>();
const viewMode = ref<"flow" | "list">("flow");
const fullscreen = ref(false);

const routerAgent = computed(() => props.agents.find((item) => item.id === "router"));
const businessAgents = computed(() => props.agents.filter((item) => item.id !== "router"));

const iconMap: Record<string, Component> = {
  guide: ShoppingCart,
  order_query: ClipboardList,
  aftersale: Headphones,
  risk_control: ShieldCheck,
  sync: RefreshCw,
};

function agentIcon(id: string): Component {
  return iconMap[id] ?? Bot;
}

function agentTone(id: string): string {
  return {
    guide: "green",
    order_query: "blue",
    aftersale: "orange",
    risk_control: "violet",
    sync: "blue",
  }[id] ?? "blue";
}

function toggleFullscreen(): void {
  fullscreen.value = !fullscreen.value;
}
</script>

<template>
  <section class="panel agent-flow-panel" :class="{ fullscreen }">
    <header class="panel-header">
      <div class="agent-panel-title">
        <h2>Agent 协作流程 / 运行状态</h2>
        <span class="agent-health"><i></i>{{ agents.length }} 个已注册</span>
      </div>
      <div class="agent-view-tools" aria-label="Agent 视图状态">
        <button type="button" :class="{ active: viewMode === 'flow' }" @click="viewMode = 'flow'"><Workflow :size="13" />流程视图</button>
        <button type="button" :class="{ active: viewMode === 'list' }" @click="viewMode = 'list'"><ListTree :size="13" />列表视图</button>
        <button class="square" type="button" :aria-label="fullscreen ? '退出全屏' : '全屏查看 Agent'" @click="toggleFullscreen">
          <Minimize2 v-if="fullscreen" :size="14" /><Maximize2 v-else :size="14" />
        </button>
      </div>
    </header>

    <div v-if="agents.length && viewMode === 'flow'" class="agent-topology">
      <article class="router-agent-card">
        <span class="agent-icon violet"><Bot :size="27" /></span>
        <div>
          <strong>{{ routerAgent?.name ?? "Router Agent" }}</strong>
          <p>{{ routerAgent?.description ?? "路由与意图识别" }}</p>
          <span class="registered-status"><i></i>已注册</span>
        </div>
      </article>

      <div class="agent-branches" aria-hidden="true"><span></span></div>

      <div class="business-agent-list">
        <article v-for="agent in businessAgents" :key="agent.id" class="business-agent-card">
          <span class="agent-icon" :class="agentTone(agent.id)">
            <component :is="agentIcon(agent.id)" :size="25" :stroke-width="1.8" />
          </span>
          <div class="agent-copy">
            <strong>{{ agent.name }}</strong>
            <p>{{ agent.description }}</p>
          </div>
          <span class="registered-status"><i></i>已注册</span>
          <span class="agent-runtime-meta"><small>类型</small><b>{{ agent.kind }}</b></span>
        </article>
      </div>
    </div>

    <div v-else-if="agents.length" class="agent-list-view">
      <article v-for="agent in agents" :key="agent.id">
        <span class="agent-icon" :class="agentTone(agent.id)"><component :is="agentIcon(agent.id)" :size="22" /></span>
        <div><strong>{{ agent.name }}</strong><p>{{ agent.description }}</p></div>
        <b>{{ agent.kind }}</b>
        <span class="registered-status"><i></i>已注册</span>
      </article>
    </div>

    <div v-else class="panel-empty">正在读取当前注册的 Agent。</div>
  </section>
</template>
