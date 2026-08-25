<script setup lang="ts">
import { BarChart3, PackageCheck, Server, ShoppingBag } from "lucide-vue-next";

import type { SourceStatus } from "@/types";
import { formatDateTime } from "@/utils/format";

defineProps<{ sources: readonly SourceStatus[]; online: boolean }>();

const icons = { tiktok: ShoppingBag, amazon: PackageCheck, google_ads: BarChart3, erp: Server };
function sourceIcon(id: string) {
  return icons[id as keyof typeof icons] ?? Server;
}
</script>

<template>
  <section class="panel reconcile-connection-panel">
    <header>
      <h2>平台连接状态</h2>
      <span :class="{ offline: !online }">{{ online ? "数据服务在线" : "数据服务离线" }}</span>
    </header>
    <div class="reconcile-source-track">
      <article v-for="source in sources" :key="source.id">
        <div class="reconcile-source-main">
          <span><component :is="sourceIcon(source.id)" :size="18" /></span>
          <strong>{{ source.name }}</strong>
          <em :class="{ waiting: source.status !== 'data_available' }"><i />{{ source.status_label }}</em>
        </div>
        <footer>最后同步 {{ formatDateTime(source.last_activity_at) }}</footer>
      </article>
      <p v-if="!sources.length">暂无数据源状态</p>
    </div>
  </section>
</template>
