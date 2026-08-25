<script setup lang="ts">
import { Activity, BookOpen, Bot, ExternalLink, Gauge, Route } from "lucide-vue-next";
import { computed } from "vue";

import type { SettingsEndpointGroup } from "./model";

const props = defineProps<{
  healthStatus: "checking" | "online" | "offline";
  responseMs: number | null;
  routeCount: number | null;
  groups: readonly SettingsEndpointGroup[];
}>();

const emit = defineEmits<{ docs: [] }>();
const abnormalCount = computed(() => (props.healthStatus === "offline" ? 1 : 0));
const displayedCount = computed(() => props.groups.reduce((total, group) => total + group.endpoints.length, 0));
const groupIcons = [Activity, Bot, Gauge, Route, BookOpen];
</script>

<template>
  <section class="panel settings-endpoint-panel">
    <header><h2>接口总览</h2><button type="button" @click="emit('docs')">查看全部接口<ExternalLink :size="11" /></button></header>
    <div class="settings-endpoint-groups">
      <article v-for="(group, index) in groups" :key="group.id">
        <div class="settings-endpoint-title"><component :is="groupIcons[index]" :size="13" /><strong>{{ group.title }}</strong></div>
        <div v-for="endpoint in group.endpoints" :key="endpoint.path" class="settings-endpoint-route">
          <em>{{ endpoint.method }}</em>
          <div><code>{{ endpoint.path }}</code><p>{{ endpoint.description }}</p></div>
          <span :class="{ offline: healthStatus === 'offline' }">{{ healthStatus === "offline" ? "异常" : "可用" }}</span>
        </div>
      </article>
    </div>
    <footer>
      <article><span>接口路由</span><strong>{{ routeCount ?? "—" }}</strong></article>
      <article><span>当前展示</span><strong>{{ displayedCount }}</strong></article>
      <article><span>服务异常</span><strong :class="{ danger: abnormalCount }">{{ abnormalCount }}</strong></article>
      <article><span>实测延迟</span><strong>{{ responseMs ?? "—" }}<small v-if="responseMs != null"> ms</small></strong></article>
    </footer>
  </section>
</template>
