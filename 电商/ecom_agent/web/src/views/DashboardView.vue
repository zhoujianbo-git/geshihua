<script setup lang="ts">
import { useRouter } from "vue-router";

import AgentFlow from "@/components/AgentFlow.vue";
import ChatWorkspace from "@/components/ChatWorkspace.vue";
import DashboardHeader from "@/components/dashboard/DashboardHeader.vue";
import DashboardMetricStrip from "@/components/dashboard/DashboardMetricStrip.vue";
import DashboardOperations from "@/components/dashboard/DashboardOperations.vue";
import { useConsoleData } from "@/composables/useConsoleData";

const router = useRouter();
const { overview, agents, syncTasks, differenceTasks, loading, refresh } = useConsoleData();
</script>

<template>
  <div class="view-page dashboard-view dashboard-reference-view">
    <DashboardHeader
      :loading="loading"
      @refresh="refresh"
      @settings="router.push({ name: 'settings' })"
    />

    <DashboardMetricStrip :overview="overview" />

    <section class="dashboard-command-grid">
      <AgentFlow :agents="agents" />
      <ChatWorkspace compact />
    </section>

    <DashboardOperations
      :sync-tasks="syncTasks"
      :difference-tasks="differenceTasks"
      :pending="overview?.pending_interventions ?? []"
    />
  </div>
</template>
