<script setup lang="ts">
import { computed } from "vue";
import { Bot, RefreshCw, ShieldAlert, TriangleAlert } from "lucide-vue-next";

import MetricCard from "@/components/MetricCard.vue";
import PageHeading from "@/components/PageHeading.vue";
import TaskTable from "@/components/TaskTable.vue";
import { useConsoleData } from "@/composables/useConsoleData";

const { agents, riskTasks, riskPage, loading, refresh } = useConsoleData();
const riskAgent = computed(() => agents.value.find((item) => item.id === "risk_control"));
</script>

<template>
  <div class="view-page standard-view risk-view">
  <PageHeading title="风控中心" subtitle="查看风险 Agent、对账告警与人工复核信号">
    <template #actions>
      <button class="secondary-action" type="button" :disabled="loading" @click="refresh">
        <RefreshCw :size="16" :class="{ spin: loading }" />刷新数据
      </button>
    </template>
  </PageHeading>

  <section class="metrics-grid page-metrics three-columns">
    <MetricCard label="高优先级差异" :value="riskPage?.summary.high ?? '—'" detail="当前风险接口返回" :icon="ShieldAlert" tone="red" />
    <MetricCard label="中优先级差异" :value="riskPage?.summary.medium ?? '—'" detail="需要业务复核" :icon="TriangleAlert" tone="orange" />
    <MetricCard label="风控 Agent" :value="riskAgent ? '已注册' : '未注册'" detail="订单风险提示" :icon="Bot" tone="violet" />
  </section>

  <section class="content-grid wide-left">
    <section class="panel task-panel">
      <header class="panel-header"><h2>风险关联记录</h2><span class="panel-note">对账异常数据</span></header>
      <TaskTable :tasks="riskTasks" empty-text="暂无高、中优先级风险记录" />
    </section>

    <aside class="panel risk-summary-panel">
      <header class="panel-header"><h2>当前风控能力</h2></header>
      <div class="risk-summary">
        <span class="summary-icon"><ShieldAlert :size="27" /></span>
        <strong>订单风险提示与人工复核</strong>
        <p>{{ riskAgent?.description ?? "当前未读取到风控 Agent 注册信息。" }}</p>
        <div class="summary-row"><span>Agent 状态</span><b>{{ riskAgent ? "已注册" : "未注册" }}</b></div>
        <div class="summary-row"><span>高优先级差异</span><b>{{ riskPage?.summary.high ?? "—" }}</b></div>
      </div>
    </aside>
  </section>
  </div>
</template>
