<script setup lang="ts">
import { computed, ref, type Component } from "vue";
import { CloudDownload, Database, Filter, Scale, X } from "lucide-vue-next";

import type { DashboardOverview, SyncTask } from "@/types";
import { formatDateTime, formatNumber } from "@/utils/format";

type FlowStage = {
  label: string;
  value: string;
  detail: string;
  status: string;
  tone: "success" | "warning";
  icon: Component;
};

const props = defineProps<{ overview?: DashboardOverview | null; tasks: readonly SyncTask[] }>();
const showHelp = ref(false);

const stages = computed<FlowStage[]>(() => {
  const platformCount = new Set(props.tasks.map((item) => item.platform)).size;
  const differenceCount = props.tasks.filter((item) => item.data_type === "对账差异").length;
  const todayOrders = props.overview?.metrics.today_orders ?? 0;
  return [
    { label: "采集", value: `${formatNumber(props.tasks.length, 0)} 条`, detail: "最近接口记录", status: props.tasks.length ? "已返回" : "待同步", tone: "success", icon: CloudDownload },
    { label: "清洗", value: `${formatNumber(platformCount, 0)} 个平台`, detail: "按平台整理记录", status: platformCount ? "已整理" : "待同步", tone: "success", icon: Filter },
    { label: "对账", value: `${formatNumber(differenceCount, 0)} 条`, detail: "当前差异记录", status: differenceCount ? "有差异" : "无差异", tone: differenceCount ? "warning" : "success", icon: Scale },
    { label: "结果", value: `${formatNumber(todayOrders, 0)} 条`, detail: "今日已同步订单", status: todayOrders ? "已落库" : "待同步", tone: "success", icon: Database },
  ];
});
</script>

<template>
  <section class="panel sync-flow-panel">
    <header class="sync-flow-header"><div><h2>同步流程</h2><p>数据从采集到落库的全链路状态</p></div><button type="button" @click="showHelp = true">流程说明</button></header>
    <div class="sync-flow-track">
      <template v-for="(stage, index) in stages" :key="stage.label">
        <article class="sync-flow-stage">
          <div class="sync-flow-stage-head"><span><component :is="stage.icon" :size="24" /></span><div><strong>{{ stage.label }}</strong><em :class="stage.tone"><i></i>{{ stage.status }}</em></div></div>
          <b>{{ stage.value }}</b>
          <p>{{ stage.detail }}</p>
        </article>
        <span v-if="index < stages.length - 1" class="sync-flow-arrow" aria-hidden="true"><i></i></span>
      </template>
    </div>
    <footer>最后同步：{{ formatDateTime(overview?.metrics.last_sync_at) }}　|　服务状态：<span>{{ overview?.service.status === "ok" ? "运行中" : "未连接" }}</span></footer>

    <div v-if="showHelp" class="sync-detail-backdrop" role="presentation" @click.self="showHelp = false">
      <section class="sync-detail-card" role="dialog" aria-modal="true" aria-label="同步流程说明">
        <header><div><h3>同步流程说明</h3><p>页面状态来自最近同步记录与当前服务概览。</p></div><button type="button" aria-label="关闭" @click="showHelp = false"><X :size="18" /></button></header>
        <ol>
          <li><b>01</b><div><strong>采集</strong><p>n8n 或同步 Agent 从平台数据源读取订单、支付与广告数据。</p></div></li>
          <li><b>02</b><div><strong>清洗</strong><p>按平台和数据类型整理字段，保留可追溯的同步时间。</p></div></li>
          <li><b>03</b><div><strong>对账</strong><p>订单与支付、广告花费与销售额进入差异检测。</p></div></li>
          <li><b>04</b><div><strong>结果</strong><p>正常数据落库，差异记录进入对账中心供人工复核。</p></div></li>
        </ol>
      </section>
    </div>
  </section>
</template>
