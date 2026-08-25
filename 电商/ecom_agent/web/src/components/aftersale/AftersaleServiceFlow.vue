<script setup lang="ts">
import { computed } from "vue";
import { Bot, CheckCircle2, ChevronRight, ClipboardCheck, Route, UserCheck } from "lucide-vue-next";

import type { AgentItem, DashboardOverview, Intervention } from "@/types";

const props = defineProps<{ overview?: DashboardOverview | null; agents: readonly AgentItem[]; pending: readonly Intervention[] }>();

const registered = (id: string) => props.agents.some((agent) => agent.id === id);
const steps = computed(() => [
  { label: "识别售后意图", value: `${props.overview?.service.active_sessions ?? 0} 个会话`, detail: registered("router") ? "Router Agent 已注册" : "Router Agent 未注册", icon: Route, tone: "blue" },
  { label: "查询政策与订单", value: `${["order_query", "aftersale"].filter(registered).length} 个服务`, detail: "订单与售后能力", icon: ClipboardCheck, tone: "blue" },
  { label: "策略匹配", value: `${props.agents.length} 个 Agent`, detail: "当前能力目录", icon: Bot, tone: "blue" },
  { label: "人工审批", value: `${props.pending.length} 条待处理`, detail: "人工介入队列", icon: UserCheck, tone: "violet" },
  { label: "闭环完成", value: props.overview?.service.status === "ok" ? "服务运行中" : "等待服务", detail: "结果回写由业务流程完成", icon: CheckCircle2, tone: "green" },
]);
</script>

<template>
  <section class="panel aftersale-flow-panel">
    <header><h2>服务流程健康度</h2><span>当前运行链路</span></header>
    <div class="aftersale-flow-track">
      <template v-for="(step, index) in steps" :key="step.label">
        <article class="aftersale-flow-step" :class="step.tone">
          <span><component :is="step.icon" :size="19" /></span>
          <div><strong>{{ step.label }}</strong><b>{{ step.value }}</b><small>{{ step.detail }}</small></div>
        </article>
        <i v-if="index < steps.length - 1" class="aftersale-flow-arrow"><ChevronRight :size="18" /></i>
      </template>
    </div>
  </section>
</template>
