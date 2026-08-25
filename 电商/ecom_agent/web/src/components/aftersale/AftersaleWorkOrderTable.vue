<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronRight, Search, SlidersHorizontal, X } from "lucide-vue-next";

import type { AgentItem, Intervention } from "@/types";
import { formatDateTime } from "@/utils/format";

const props = defineProps<{
  tickets: readonly Intervention[];
  agents: readonly AgentItem[];
  generatedAt?: string;
  decisionBusy?: string;
}>();
const emit = defineEmits<{ decision: [id: string, approved: boolean] }>();

const query = ref("");
const statusFilter = ref("all");
const activeTab = ref<"all" | "pending" | "closed">("all");
const selected = ref<Intervention | null>(null);
const aftersaleAgent = computed(() => props.agents.find((agent) => agent.id === "aftersale"));

function elapsedMinutes(item: Intervention): number {
  const end = props.generatedAt ? new Date(props.generatedAt).getTime() : Date.now();
  const start = new Date(item.created_at).getTime();
  return Math.max(0, Math.floor((end - start) / 60000));
}

function elapsedLabel(item: Intervention): string {
  const minutes = elapsedMinutes(item);
  if (minutes < 60) return `${minutes} 分钟`;
  const hours = Math.floor(minutes / 60);
  return `${hours} 小时 ${minutes % 60} 分钟`;
}

function requestType(reason: string): string {
  return reason.split(":")[0]?.trim() || "人工介入";
}

function statusLabel(status: Intervention["status"]): string {
  return { pending: "待人工审批", approved: "已通过", rejected: "已驳回" }[status];
}

function decide(item: Intervention, approved: boolean): void {
  emit("decision", item.id, approved);
  selected.value = null;
}

const pendingCount = computed(() => props.tickets.filter((item) => item.status === "pending").length);
const closedCount = computed(() => props.tickets.length - pendingCount.value);

const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase();
  return props.tickets.filter((item) => {
    const closed = item.status !== "pending";
    if ((statusFilter.value === "pending" || activeTab.value === "pending") && closed) return false;
    if ((statusFilter.value === "closed" || activeTab.value === "closed") && !closed) return false;
    return !keyword || [item.id, item.reason, item.thread_id].some((value) => value.toLowerCase().includes(keyword));
  });
});
</script>

<template>
  <section class="panel aftersale-workorder-panel">
    <header class="aftersale-workorder-header">
      <div><h2>售后任务日志</h2><span>当前 {{ pendingCount }} 条待处理</span></div>
      <div class="aftersale-workorder-tools">
        <label><Search :size="13" /><input v-model="query" type="search" placeholder="搜索工单号、原因或线程" /></label>
        <label><SlidersHorizontal :size="13" /><select v-model="statusFilter" aria-label="状态筛选"><option value="all">全部状态</option><option value="pending">待处理</option><option value="closed">已完成</option></select></label>
      </div>
    </header>

    <nav class="aftersale-workorder-tabs">
      <button type="button" :class="{ active: activeTab === 'all' }" @click="activeTab = 'all'">全部 <span>{{ tickets.length }}</span></button>
      <button type="button" :class="{ active: activeTab === 'pending' }" @click="activeTab = 'pending'">待人工 <span>{{ pendingCount }}</span></button>
      <button type="button" :class="{ active: activeTab === 'closed' }" @click="activeTab = 'closed'">已闭环 <span>{{ closedCount }}</span></button>
    </nav>

    <div class="aftersale-workorder-table-wrap">
      <table class="aftersale-workorder-table">
        <thead><tr><th>工单号</th><th>请求类型</th><th>当前状态</th><th>优先级</th><th>责任 Agent</th><th>更新时间</th><th>等待时长</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="item in filtered" :key="item.id">
            <td>{{ item.id }}</td>
            <td>{{ requestType(item.reason) }}</td>
            <td><span class="aftersale-status-chip" :class="item.status">{{ statusLabel(item.status) }}</span></td>
            <td><span class="aftersale-priority-dot" :class="{ urgent: elapsedMinutes(item) >= 30 }" />{{ elapsedMinutes(item) >= 30 ? "需关注" : "常规" }}</td>
            <td><span class="aftersale-agent-avatar">A</span>{{ aftersaleAgent?.name ?? "售后 Agent" }}</td>
            <td>{{ formatDateTime(item.created_at) }}</td>
            <td :class="{ 'aftersale-waiting-danger': elapsedMinutes(item) >= 30 }">{{ elapsedLabel(item) }}</td>
            <td><button type="button" @click="selected = item">查看 <ChevronRight :size="11" /></button></td>
          </tr>
          <tr v-if="filtered.length === 0"><td class="aftersale-workorder-empty" colspan="8">当前筛选条件下暂无售后工单</td></tr>
        </tbody>
      </table>
    </div>
    <footer>共 {{ filtered.length }} 条当前记录</footer>

    <div v-if="selected" class="aftersale-detail-backdrop" @click.self="selected = null">
      <article class="aftersale-detail-card">
        <header><h3>工单详情</h3><button type="button" aria-label="关闭" @click="selected = null"><X :size="16" /></button></header>
        <dl>
          <div><dt>工单号</dt><dd>{{ selected.id }}</dd></div>
          <div><dt>介入原因</dt><dd>{{ selected.reason }}</dd></div>
          <div><dt>会话线程</dt><dd>{{ selected.thread_id }}</dd></div>
          <div><dt>责任 Agent</dt><dd>{{ aftersaleAgent?.name ?? "售后 Agent" }}</dd></div>
          <div><dt>处理状态</dt><dd>{{ statusLabel(selected.status) }}</dd></div>
          <div><dt>创建时间</dt><dd>{{ formatDateTime(selected.created_at) }}</dd></div>
          <div v-if="selected.resolved_at"><dt>处理时间</dt><dd>{{ formatDateTime(selected.resolved_at) }}</dd></div>
          <div v-if="selected.review_comment"><dt>处理备注</dt><dd>{{ selected.review_comment }}</dd></div>
          <div><dt>等待时长</dt><dd>{{ elapsedLabel(selected) }}</dd></div>
        </dl>
        <footer v-if="selected.status === 'pending' && selected.actionable" class="aftersale-decision-actions">
          <button type="button" :disabled="decisionBusy === selected.id" @click="decide(selected, false)">驳回</button>
          <button class="primary-action" type="button" :disabled="decisionBusy === selected.id" @click="decide(selected, true)">通过</button>
        </footer>
        <p v-else-if="selected.status === 'pending'" class="aftersale-decision-note">该任务等待自动化回调，不支持在此手工处理。</p>
      </article>
    </div>
  </section>
</template>
