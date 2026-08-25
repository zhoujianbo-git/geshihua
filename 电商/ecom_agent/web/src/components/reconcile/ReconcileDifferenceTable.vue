<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal, X } from "lucide-vue-next";

import type { SyncTask } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

const props = defineProps<{ tasks: readonly SyncTask[]; total: number }>();
const query = ref("");
const resultFilter = ref("all");
const activeTab = ref("all");
const page = ref(1);
const pageSize = 6;
const detailTask = ref<SyncTask | null>(null);

const labels: Record<string, string> = {
  missing_payment: "缺失支付记录",
  extra_payment: "额外支付差异",
  low_roas: "ROAS 低异常",
};
const ruleCodes: Record<string, string> = {
  missing_payment: "R-102",
  extra_payment: "R-205",
  low_roas: "R-408",
};

function platformLabel(platform: string): string {
  return ({ tiktok: "TikTok Shop", amazon: "Amazon", google_ads: "Google Ads", erp: "ERP 系统" } as Record<string, string>)[platform.toLowerCase()] ?? platform;
}

function diffLabel(task: SyncTask): string {
  return labels[task.result ?? ""] ?? task.result ?? "未分类差异";
}

function priority(task: SyncTask): { label: string; tone: string } {
  if (task.severity === "high") return { label: "高优先级", tone: "danger" };
  if (task.severity === "medium") return { label: "待复核", tone: "warning" };
  if (task.severity === "low") return { label: "低优先级", tone: "info" };
  if (task.result === "missing_payment") return { label: "高优先级", tone: "danger" };
  if (task.result === "extra_payment") return { label: "待复核", tone: "warning" };
  return { label: "已归类", tone: "info" };
}

function comparison(task: SyncTask): string {
  if (task.expected == null || task.actual == null) return task.status;
  return `${formatNumber(task.expected)} → ${formatNumber(task.actual)}`;
}

const tabs = computed(() => [
  { value: "all", label: "全部记录", count: props.tasks.length },
  { value: "missing_payment", label: "缺失支付", count: props.tasks.filter((task) => task.result === "missing_payment").length },
  { value: "extra_payment", label: "额外支付", count: props.tasks.filter((task) => task.result === "extra_payment").length },
  { value: "low_roas", label: "ROAS 异常", count: props.tasks.filter((task) => task.result === "low_roas").length },
]);

const filteredTasks = computed(() => {
  const keyword = query.value.trim().toLowerCase();
  return props.tasks.filter((task) => {
    if (activeTab.value !== "all" && task.result !== activeTab.value) return false;
    if (resultFilter.value !== "all" && task.result !== resultFilter.value) return false;
    if (!keyword) return true;
    return [task.platform, task.result, task.status, diffLabel(task)].some((value) => value?.toLowerCase().includes(keyword));
  });
});

const pageCount = computed(() => Math.max(1, Math.ceil(filteredTasks.value.length / pageSize)));
const pageTasks = computed(() => filteredTasks.value.slice((page.value - 1) * pageSize, page.value * pageSize));

watch([query, resultFilter, activeTab, () => props.tasks], () => { page.value = 1; });
</script>

<template>
  <section class="panel reconcile-difference-panel">
    <header class="reconcile-difference-header">
      <div>
        <h2>差异记录</h2>
        <span>最近 {{ tasks.length }} 条 / 累计 {{ total }} 条</span>
      </div>
      <div class="reconcile-table-tools">
        <label><Search :size="13" /><input v-model="query" type="search" placeholder="搜索平台或差异类型" /></label>
        <label class="reconcile-filter-select"><SlidersHorizontal :size="13" /><select v-model="resultFilter" aria-label="差异类型筛选"><option value="all">筛选</option><option value="missing_payment">缺失支付</option><option value="extra_payment">额外支付</option><option value="low_roas">ROAS 异常</option></select></label>
      </div>
    </header>

    <nav class="reconcile-table-tabs" aria-label="差异分类">
      <button v-for="tab in tabs" :key="tab.value" type="button" :class="{ active: activeTab === tab.value }" @click="activeTab = tab.value">
        {{ tab.label }} <span>{{ tab.count }}</span>
      </button>
    </nav>

    <div class="reconcile-table-wrap">
      <table class="reconcile-table">
        <thead><tr><th>平台</th><th>差异类型</th><th>规则级别</th><th>对账结果</th><th>更新时间</th><th>规则命中</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="(task, index) in pageTasks" :key="`${task.platform}-${task.result}-${task.updated_at}-${index}`">
            <td><span class="reconcile-platform-mark">{{ platformLabel(task.platform).slice(0, 1) }}</span>{{ platformLabel(task.platform) }}</td>
            <td>{{ diffLabel(task) }}</td>
            <td><span class="reconcile-priority" :class="priority(task).tone">{{ priority(task).label }}</span></td>
            <td><span class="reconcile-result-dot" />{{ comparison(task) }}</td>
            <td>{{ formatDateTime(task.updated_at) }}</td>
            <td>{{ task.rule ?? ruleCodes[task.result ?? ""] ?? "待分类" }}</td>
            <td><button type="button" @click="detailTask = task">查看详情 <ChevronRight :size="11" /></button></td>
          </tr>
          <tr v-if="pageTasks.length === 0"><td class="reconcile-table-empty" colspan="7">当前筛选条件下暂无差异记录</td></tr>
        </tbody>
      </table>
    </div>

    <footer class="reconcile-table-footer">
      <span>当前显示 {{ filteredTasks.length }} 条最近记录</span>
      <div><button type="button" :disabled="page === 1" @click="page--"><ChevronLeft :size="13" /></button><b>{{ page }}</b><span>/ {{ pageCount }}</span><button type="button" :disabled="page === pageCount" @click="page++"><ChevronRight :size="13" /></button></div>
    </footer>

    <div v-if="detailTask" class="reconcile-detail-backdrop" @click.self="detailTask = null">
      <article class="reconcile-detail-card">
        <header><h3>差异详情</h3><button type="button" aria-label="关闭" @click="detailTask = null"><X :size="16" /></button></header>
        <dl><div><dt>平台</dt><dd>{{ platformLabel(detailTask.platform) }}</dd></div><div><dt>差异类型</dt><dd>{{ diffLabel(detailTask) }}</dd></div><div><dt>业务标识</dt><dd>{{ detailTask.reference_id ?? "—" }}</dd></div><div><dt>严重级别</dt><dd>{{ detailTask.severity ?? "未标记" }}</dd></div><div><dt>预期 / 实际</dt><dd>{{ comparison(detailTask) }}</dd></div><div><dt>差异金额</dt><dd>{{ detailTask.amount == null ? "—" : formatNumber(detailTask.amount) }}</dd></div><div><dt>规则命中</dt><dd>{{ detailTask.rule ?? ruleCodes[detailTask.result ?? ""] ?? "待分类" }}</dd></div><div><dt>详细说明</dt><dd>{{ detailTask.detail || "—" }}</dd></div><div><dt>更新时间</dt><dd>{{ formatDateTime(detailTask.updated_at) }}</dd></div></dl>
      </article>
    </div>
  </section>
</template>
