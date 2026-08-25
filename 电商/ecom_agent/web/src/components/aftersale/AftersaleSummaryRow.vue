<script setup lang="ts">
import { computed } from "vue";
import { Bot, ShieldCheck } from "lucide-vue-next";

import type { AgentItem, DashboardOverview, Intervention } from "@/types";
import { formatDateTime } from "@/utils/format";

const props = defineProps<{ overview?: DashboardOverview | null; agents: readonly AgentItem[]; tickets: readonly Intervention[] }>();
const strategyAgents = computed(() => props.agents.filter((agent) => ["router", "order_query", "aftersale", "risk_control"].includes(agent.id)).slice(0, 4));
const kindRows = computed(() => {
  const map = new Map<string, number>();
  props.agents.forEach((agent) => map.set(agent.kind, (map.get(agent.kind) ?? 0) + 1));
  const max = Math.max(1, ...map.values());
  return [...map].map(([kind, count]) => ({ kind, count, ratio: count / max * 100 }));
});
function statusLabel(status: Intervention["status"]): string {
  return { pending: "待处理", approved: "已通过", rejected: "已驳回" }[status];
}
</script>

<template>
  <section class="aftersale-summary-grid">
    <section class="panel aftersale-strategy-panel">
      <header><h2>自动处理策略</h2><span>已注册能力</span></header>
      <div class="aftersale-strategy-table">
        <article v-for="agent in strategyAgents" :key="agent.id"><strong>{{ agent.name }}</strong><span>{{ agent.kind }}</span><p>{{ agent.description }}</p><em><i />已启用</em></article>
        <p v-if="!strategyAgents.length" class="aftersale-summary-empty">暂无已注册处理能力</p>
      </div>
    </section>

    <section class="panel aftersale-agent-panel">
      <header><h2>Agent 能力概览</h2><span>当前目录</span></header>
      <div class="aftersale-agent-overview">
        <div class="aftersale-agent-total"><span><Bot :size="16" /></span><strong>{{ agents.length }}</strong><small>注册 Agent</small></div>
        <div class="aftersale-kind-list"><article v-for="row in kindRows" :key="row.kind"><span>{{ row.kind }}</span><div><b :style="{ width: `${row.ratio}%` }" /></div><strong>{{ row.count }}</strong></article></div>
      </div>
    </section>

    <section class="panel aftersale-review-panel">
      <header><h2>最近复核记录</h2><span>共 {{ tickets.length }} 条</span></header>
      <div class="aftersale-review-list">
        <article v-for="item in tickets" :key="item.id"><span><ShieldCheck :size="15" /></span><div><strong>{{ item.id }}</strong><p>{{ item.reason }}</p></div><em>{{ statusLabel(item.status) }}</em><time>{{ formatDateTime(item.resolved_at ?? item.created_at) }}</time></article>
        <p v-if="!tickets.length" class="aftersale-summary-empty">暂无人工复核记录</p>
      </div>
    </section>
  </section>
</template>
