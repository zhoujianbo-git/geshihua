<script setup lang="ts">
import { computed, ref } from "vue";
import { CheckCircle2, ChevronDown, ChevronUp, LoaderCircle, Radar, TriangleAlert } from "lucide-vue-next";

import type { ExecutionStep } from "@/composables/useAgentConversation";

const props = defineProps<{
  steps: readonly ExecutionStep[];
  intentLabel: string;
  sending: boolean;
  totalDurationMs: number;
}>();
const collapsed = ref(false);
const hasError = computed(() => props.steps.some((step) => step.status === "error"));

function formatStepTime(value: number): string {
  return new Intl.DateTimeFormat("zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(value);
}
</script>

<template>
  <section class="panel execution-panel">
    <header class="panel-header">
      <h2>执行过程</h2>
      <button class="execution-collapse" type="button" :disabled="!steps.length" @click="collapsed = !collapsed">
        {{ collapsed ? "展开全部" : "收起全部" }}<ChevronDown v-if="collapsed" :size="13" /><ChevronUp v-else :size="13" />
      </button>
    </header>

    <div class="execution-intent" :class="{ waiting: !steps.length }">
      <span><Radar :size="19" /></span>
      <div><strong>{{ steps.length ? `已识别意图：${intentLabel}` : "等待用户消息" }}</strong><small>{{ steps.length ? "路由结果来自后端本轮响应" : "发送消息后展示真实执行节点" }}</small></div>
      <em v-if="steps.length">已记录</em>
    </div>

    <div v-if="steps.length && !collapsed" class="execution-timeline">
      <article v-for="(step, index) in steps" :key="step.id" class="execution-step" :class="step.status">
        <time>{{ formatStepTime(step.createdAt) }}</time>
        <span class="execution-dot"><TriangleAlert v-if="step.status === 'error'" :size="14" /><CheckCircle2 v-else :size="14" /></span>
        <div class="execution-step-card">
          <header><strong>{{ index + 1 }}. {{ step.title }}</strong><span><i></i>{{ step.status === "error" ? "失败" : "已完成" }}</span></header>
          <p>{{ step.description }}</p>
          <div>{{ step.detail }}<small v-if="step.durationMs">耗时 {{ step.durationMs }} ms</small></div>
        </div>
      </article>
      <article v-if="sending" class="execution-step running">
        <time>执行中</time><span class="execution-dot"><LoaderCircle :size="14" class="spin" /></span>
        <div class="execution-step-card"><header><strong>正在等待业务 Agent</strong></header><p>后端正在处理本轮请求</p></div>
      </article>
    </div>
    <div v-else-if="!steps.length" class="execution-empty"><Radar :size="26" /><strong>暂无执行记录</strong><p>左侧发送问题后，这里会展示 Router Agent 和业务 Agent 的真实执行结果。</p></div>
    <div v-else class="execution-empty compact"><Radar :size="24" /><strong>执行记录已收起</strong><p>点击“展开全部”恢复时间线。</p></div>

    <footer class="execution-summary" :class="{ waiting: !steps.length, error: hasError }">
      <span><TriangleAlert v-if="hasError" :size="16" /><CheckCircle2 v-else :size="16" />{{ hasError ? "任务执行失败" : steps.length ? "任务已完成" : "等待任务" }}</span>
      <p v-if="steps.length && !hasError">总用时 {{ totalDurationMs }} ms　|　执行 {{ Math.max(steps.length - 2, 1) }} 个业务节点</p>
      <p v-else-if="hasError">请根据失败节点信息检查服务配置后重试</p>
      <p v-else>暂无可汇总的数据</p>
    </footer>
  </section>
</template>
