<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import SettingsConfigCenter from "@/components/settings/SettingsConfigCenter.vue";
import SettingsDetailModal from "@/components/settings/SettingsDetailModal.vue";
import SettingsEndpointOverview from "@/components/settings/SettingsEndpointOverview.vue";
import SettingsMetricStrip from "@/components/settings/SettingsMetricStrip.vue";
import SettingsOperationsGrid from "@/components/settings/SettingsOperationsGrid.vue";
import SettingsPageHeader from "@/components/settings/SettingsPageHeader.vue";
import type { SettingsDetail, SettingsEndpoint, SettingsEndpointGroup } from "@/components/settings/model";
import { useConsoleData } from "@/composables/useConsoleData";
import { formatDateTime } from "@/utils/format";

const { overview, consoleSettings, healthStatus, loading, refresh } = useConsoleData();
const responseMs = ref<number | null>(null);
const probing = ref(false);
const activeDetail = ref<SettingsDetail | null>(null);
const routeCount = ref<number | null>(null);
const endpointGroups = ref<SettingsEndpointGroup[]>([]);

const apiOrigin = computed(() =>
  import.meta.env.VITE_API_ORIGIN ||
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : window.location.origin),
);
const consoleUrl = computed(() => `${apiOrigin.value.replace(/\/$/, "")}/console/`);

async function probeHealth(): Promise<void> {
  const startedAt = performance.now();
  try {
    const response = await fetch(`${apiOrigin.value.replace(/\/$/, "")}/api/health`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    responseMs.value = Math.max(1, Math.round(performance.now() - startedAt));
  } catch {
    responseMs.value = null;
  }
  try {
    const response = await fetch(`${apiOrigin.value.replace(/\/$/, "")}/openapi.json`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const schema = await response.json() as {
      paths?: Record<string, Record<string, { summary?: string; tags?: string[] }>>;
    };
    const methods = new Set(["get", "post", "put", "patch", "delete"]);
    const grouped = new Map<string, SettingsEndpoint[]>();
    for (const [path, operations] of Object.entries(schema.paths ?? {})) {
      for (const [method, operation] of Object.entries(operations)) {
        const normalizedMethod = method.toLowerCase();
        if (!methods.has(normalizedMethod)) continue;
        const tag = operation.tags?.[0] || "其他接口";
        const endpoints = grouped.get(tag) ?? [];
        endpoints.push({
          method: normalizedMethod.toUpperCase() as SettingsEndpoint["method"],
          path,
          description: operation.summary || "FastAPI 接口",
        });
        grouped.set(tag, endpoints);
      }
    }
    routeCount.value = [...grouped.values()].reduce((total, endpoints) => total + endpoints.length, 0);
    endpointGroups.value = [...grouped.entries()].slice(0, 5).map(([title, endpoints], index) => ({
      id: `${title}-${index}`,
      title,
      endpoints: endpoints.slice(0, 2),
    }));
  } catch {
    routeCount.value = null;
    endpointGroups.value = [];
  }
}

async function refreshAll(): Promise<void> {
  probing.value = true;
  try {
    await Promise.all([refresh(), probeHealth()]);
  } finally {
    probing.value = false;
  }
}

function openDocs(): void {
  window.open(`${apiOrigin.value.replace(/\/$/, "")}/docs`, "_blank", "noopener,noreferrer");
}

function exportConfiguration(): void {
  const payload = {
    exported_at: new Date().toISOString(),
    service: overview.value?.service ?? null,
    feishu: overview.value
      ? {
          configured: overview.value.feishu.configured,
          thread_running: overview.value.feishu.thread_running,
          last_error: overview.value.feishu.last_error,
        }
      : null,
    web_application_url: consoleUrl.value,
    access_policy: "console-public-with-chat-rate-limit",
    registered_openapi_routes: routeCount.value,
    runtime_settings: consoleSettings.value,
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `ecom-agent-config-${new Date().toISOString().slice(0, 10)}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

function detailFor(id: string): SettingsDetail {
  const common: Record<string, SettingsDetail> = {
    service: {
      title: "服务配置",
      description: "当前 FastAPI 服务的只读运行信息。",
      rows: [
        { label: "服务地址", value: apiOrigin.value },
        { label: "服务端口", value: String(overview.value?.service.port ?? "—") },
        { label: "运行状态", value: healthStatus.value === "online" ? "正常" : "未连接" },
        { label: "状态时间", value: formatDateTime(overview.value?.generated_at) },
      ],
    },
    feishu: {
      title: "飞书接入",
      description: "仅展示连接状态，不在网页中暴露 App Secret。",
      rows: [
        { label: "应用凭证", value: overview.value?.feishu.configured ? "已配置" : "未配置" },
        { label: "事件长连接", value: overview.value?.feishu.thread_running ? "运行中" : "未运行" },
        { label: "最近错误", value: overview.value?.feishu.last_error || "无" },
        { label: "网页应用入口", value: consoleUrl.value },
      ],
    },
    webapp: {
      title: "Web 应用入口",
      description: "此地址可用于飞书开发者后台的网页应用桌面端主页。",
      rows: [
        { label: "控制台地址", value: consoleUrl.value },
        { label: "当前状态", value: healthStatus.value === "online" ? "可访问" : "不可访问" },
        { label: "本地开发", value: /localhost|127\.0\.0\.1/.test(apiOrigin.value) ? "是" : "否" },
      ],
    },
    loopback: {
      title: "本地联调",
      description: "开发环境的服务入口与接口文档位置。",
      rows: [
        { label: "服务入口", value: apiOrigin.value },
        { label: "控制台入口", value: consoleUrl.value },
        { label: "接口文档", value: `${apiOrigin.value.replace(/\/$/, "")}/docs` },
      ],
    },
    access: {
      title: "访问控制",
      description: "当前控制台按项目要求无需用户手工填写密钥。",
      rows: [
        { label: "控制台页面", value: "免密访问" },
        { label: "仪表盘接口", value: "免密访问" },
        { label: "聊天接口", value: "免密访问，参与通用限流" },
        { label: "敏感凭证", value: "页面不展示" },
      ],
    },
    logging: {
      title: "日志与监控",
      description: "项目已启用服务日志与健康检查。",
      rows: [
        { label: "健康接口", value: "/api/health" },
        { label: "运行概览", value: "/api/dashboard/overview" },
        { label: "当前状态", value: healthStatus.value === "online" ? "正常" : "待检查" },
      ],
    },
    n8n: {
      title: "n8n 自动化",
      description: "仅展示自动化服务的脱敏连接信息。",
      rows: [
        { label: "配置状态", value: consoleSettings.value?.n8n.configured ? "已配置" : "未配置" },
        { label: "服务来源", value: consoleSettings.value?.n8n.origin || "—" },
        { label: "回调地址", value: consoleSettings.value?.n8n.callback_configured ? "已配置" : "未配置" },
      ],
    },
    llm: {
      title: "模型服务",
      description: "模型凭证不会返回到管理页面。",
      rows: [
        { label: "配置状态", value: consoleSettings.value?.llm.configured ? "已配置" : "未配置" },
        { label: "模型", value: consoleSettings.value?.llm.model || "—" },
        { label: "服务来源", value: consoleSettings.value?.llm.origin || "—" },
      ],
    },
    checks: {
      title: "状态检查",
      description: "本次页面刷新读取到的服务状态。",
      rows: [
        { label: "服务健康", value: healthStatus.value === "online" ? "正常" : "异常" },
        { label: "飞书事件", value: overview.value?.feishu.thread_running ? "正常" : "异常" },
        { label: "活跃会话", value: String(overview.value?.service.active_sessions ?? 0) },
        { label: "检查时间", value: formatDateTime(overview.value?.generated_at) },
      ],
    },
    network: {
      title: "网页应用网络说明",
      description: "飞书客户端需要访问可公开解析且证书有效的 HTTPS 地址。",
      rows: [
        { label: "当前入口", value: consoleUrl.value },
        { label: "本地地址", value: "仅用于本机开发测试" },
        { label: "正式环境", value: "配置 HTTPS 域名并发布飞书应用版本" },
      ],
    },
    backup: {
      title: "备份范围",
      description: "建议纳入常规备份的项目数据。",
      rows: [
        { label: "知识文档", value: "storage/knowledge_files" },
        { label: "向量与业务数据", value: "storage 目录" },
        { label: "工作流配置", value: "n8n_workflows 目录" },
        { label: "环境配置", value: "仅备份到受控位置" },
      ],
    },
  };
  if (id === "maintenance" || id === "recommendations") {
    return {
      title: "系统维护",
      description: "当前页面提供只读检查，不执行重启、清理或删除操作。",
      rows: [
        { label: "服务健康", value: healthStatus.value === "online" ? "正常" : "异常" },
        { label: "飞书连接", value: overview.value?.feishu.thread_running ? "正常" : "异常" },
        { label: "待人工介入", value: String(overview.value?.pending_interventions.length ?? 0) },
        { label: "活跃会话", value: String(overview.value?.service.active_sessions ?? 0) },
      ],
    };
  }
  return common[id] ?? common.service;
}

function openDetail(id: string): void {
  activeDetail.value = detailFor(id);
}

onMounted(probeHealth);
</script>

<template>
  <div class="view-page settings-reference-view">
    <SettingsPageHeader
      :loading="loading || probing"
      @refresh="refreshAll"
      @export="exportConfiguration"
      @maintenance="openDetail('maintenance')"
    />

    <SettingsMetricStrip :overview="overview" :health-status="healthStatus" :response-ms="responseMs" />

    <section class="settings-reference-workspace">
      <SettingsConfigCenter
        :overview="overview"
        :settings="consoleSettings"
        :health-status="healthStatus"
        @open="openDetail"
      />
      <SettingsEndpointOverview
        :health-status="healthStatus"
        :response-ms="responseMs"
        :route-count="routeCount"
        :groups="endpointGroups"
        @docs="openDocs"
      />
      <SettingsOperationsGrid
        :overview="overview"
        :health-status="healthStatus"
        :api-origin="apiOrigin"
        :route-count="routeCount"
        @open="openDetail"
      />
    </section>

    <SettingsDetailModal v-if="activeDetail" :detail="activeDetail" @close="activeDetail = null" />
  </div>
</template>
