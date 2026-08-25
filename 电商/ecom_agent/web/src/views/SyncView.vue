<script setup lang="ts">
import SyncFlowPanel from "@/components/sync/SyncFlowPanel.vue";
import SyncMetricStrip from "@/components/sync/SyncMetricStrip.vue";
import SyncPageHeader from "@/components/sync/SyncPageHeader.vue";
import SyncStatusSidebar from "@/components/sync/SyncStatusSidebar.vue";
import SyncTaskLog from "@/components/sync/SyncTaskLog.vue";
import { useConsoleData } from "@/composables/useConsoleData";

const { overview, syncTasks, sources, healthStatus, loading, refresh } = useConsoleData();
</script>

<template>
  <div class="view-page sync-reference-view">
    <SyncPageHeader :loading="loading" @refresh="refresh" />
    <SyncMetricStrip :overview="overview" :tasks="syncTasks" />

    <section class="sync-reference-body">
      <div class="sync-reference-main">
        <SyncFlowPanel :overview="overview" :tasks="syncTasks" />
        <SyncTaskLog :tasks="syncTasks" />
      </div>
      <SyncStatusSidebar
        :overview="overview"
        :tasks="syncTasks"
        :sources="sources"
        :online="healthStatus === 'online'"
      />
    </section>
  </div>
</template>
