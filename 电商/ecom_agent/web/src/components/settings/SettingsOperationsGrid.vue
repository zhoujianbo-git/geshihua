<script setup lang="ts">
import { Bot, CheckCircle2, ChevronRight, DatabaseBackup, ExternalLink, ShieldCheck, Sparkles } from "lucide-vue-next";
import { computed } from "vue";

import type { DashboardOverview } from "@/types";
import { formatDateTime } from "@/utils/format";

const props = defineProps<{
  overview: DashboardOverview | null;
  healthStatus: "checking" | "online" | "offline";
  apiOrigin: string;
  routeCount: number | null;
}>();

const emit = defineEmits<{ open: [id: string] }>();

const snapshotTime = computed(() => formatDateTime(props.overview?.generated_at));
const snapshots = computed(() => [
  { label: "服务状态快照", detail: props.healthStatus === "online" ? "FastAPI 服务在线" : "服务未连接" },
  { label: "飞书连接读取", detail: props.overview?.feishu.thread_running ? "事件长连接运行中" : "事件长连接未运行" },
  { label: "Web 入口检查", detail: `${props.apiOrigin}/console/` },
  { label: "OpenAPI 路由读取", detail: props.routeCount == null ? "暂未读取路由数量" : `已识别 ${props.routeCount} 条服务路由` },
]);

const checks = computed(() => [
  { label: "服务健康检查", ok: props.healthStatus === "online" },
  { label: "飞书事件连接状态", ok: Boolean(props.overview?.feishu.thread_running) },
  { label: "Web 入口可用性", ok: props.healthStatus === "online" },
  { label: "数据接口连通性", ok: Boolean(props.overview) },
  { label: "OpenAPI 路由读取", ok: props.routeCount != null && props.routeCount > 0 },
]);

const localMode = computed(() => /localhost|127\.0\.0\.1/.test(props.apiOrigin));
const recommendations = computed(() => [
  {
    id: "network",
    title: localMode.value ? "上线前配置 HTTPS 公网地址" : "定期检查公网入口证书",
    description: localMode.value ? "当前为本地开发地址，飞书网页应用正式发布前需使用可访问的 HTTPS 地址。" : "保持飞书网页应用入口和服务证书持续有效。",
    icon: ShieldCheck,
    tone: "blue",
    action: "查看说明",
  },
  {
    id: "backup",
    title: "定期备份业务数据",
    description: "建议备份知识文档、运行数据库与工作流配置，避免本机故障造成数据丢失。",
    icon: DatabaseBackup,
    tone: "violet",
    action: "查看范围",
  },
]);
</script>

<template>
  <section class="settings-operations-grid">
    <article class="panel settings-snapshot-panel">
      <header><h2>运行快照</h2><span>{{ snapshotTime }}</span></header>
      <ol>
        <li v-for="item in snapshots" :key="item.label"><i></i><div><strong>{{ item.label }}</strong><p>{{ item.detail }}</p></div><span>已读取</span></li>
      </ol>
    </article>

    <article class="panel settings-check-panel">
      <header><h2>近期状态检查</h2><button type="button" @click="emit('open', 'checks')">查看全部</button></header>
      <ul>
        <li v-for="item in checks" :key="item.label">
          <CheckCircle2 :size="14" :class="{ offline: !item.ok }" />
          <span>{{ item.label }}</span><time>{{ snapshotTime }}</time><em :class="{ offline: !item.ok }">{{ item.ok ? "正常" : "异常" }}</em>
        </li>
      </ul>
    </article>

    <article class="panel settings-advice-panel">
      <header><h2>维护建议</h2><span><Sparkles :size="13" />智能建议</span></header>
      <div>
        <article v-for="item in recommendations" :key="item.id">
          <span :class="item.tone"><component :is="item.icon" :size="19" /></span>
          <div><strong>{{ item.title }}</strong><p>{{ item.description }}</p></div>
          <button type="button" @click="emit('open', item.id)">{{ item.action }}</button>
        </article>
      </div>
      <footer><button type="button" @click="emit('open', 'recommendations')">查看全部建议<ChevronRight :size="12" /></button></footer>
    </article>
  </section>
</template>
