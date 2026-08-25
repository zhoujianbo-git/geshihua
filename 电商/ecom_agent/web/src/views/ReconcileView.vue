<script setup lang="ts">
import { computed, ref } from "vue";

import ReconcileConnectionStrip from "@/components/reconcile/ReconcileConnectionStrip.vue";
import ReconcileDifferenceTable from "@/components/reconcile/ReconcileDifferenceTable.vue";
import ReconcileInsightSidebar from "@/components/reconcile/ReconcileInsightSidebar.vue";
import ReconcileMetricStrip from "@/components/reconcile/ReconcileMetricStrip.vue";
import ReconcilePageHeader from "@/components/reconcile/ReconcilePageHeader.vue";
import ReconcileSummaryRow from "@/components/reconcile/ReconcileSummaryRow.vue";
import { useConsoleData } from "@/composables/useConsoleData";

const { overview, sources, reconcilePage, healthStatus, loading, refresh } = useConsoleData();
const selectedPlatform = ref("all");
const selectedRange = ref("all");

const differenceTasks = computed(() => reconcilePage.value?.items ?? []);

const platformOptions = computed(() => {
  const labels = new Map([
    ["tiktok", "TikTok Shop"],
    ["amazon", "Amazon"],
    ["google_ads", "Google Ads"],
    ["erp", "ERP 系统"],
  ]);
  const values = new Set(differenceTasks.value.map((task) => task.platform.toLowerCase()));
  return [...values].map((value) => ({ value, label: labels.get(value) ?? value }));
});

const scopedTasks = computed(() => {
  const now = Date.now();
  const rangeMs = selectedRange.value === "24h"
    ? 24 * 60 * 60 * 1000
    : selectedRange.value === "7d"
      ? 7 * 24 * 60 * 60 * 1000
      : null;

  return differenceTasks.value.filter((task) => {
    if (selectedPlatform.value !== "all" && task.platform.toLowerCase() !== selectedPlatform.value) return false;
    if (!rangeMs) return true;
    if (!task.updated_at) return false;
    const timestamp = new Date(task.updated_at).getTime();
    return Number.isFinite(timestamp) && now - timestamp <= rangeMs;
  });
});
</script>

<template>
  <div class="view-page reconcile-reference-view">
    <ReconcilePageHeader
      :loading="loading"
      :platforms="platformOptions"
      :selected-platform="selectedPlatform"
      :selected-range="selectedRange"
      @refresh="refresh"
      @update:platform="selectedPlatform = $event"
      @update:range="selectedRange = $event"
    />

    <section class="reconcile-reference-content">
      <section class="reconcile-reference-top">
        <div class="reconcile-reference-main">
          <ReconcileMetricStrip
            :overview="overview"
            :tasks="scopedTasks"
            :online="healthStatus === 'online'"
          />
          <ReconcileConnectionStrip :sources="sources" :online="healthStatus === 'online'" />
          <ReconcileDifferenceTable
            :tasks="scopedTasks"
            :total="overview?.metrics.reconcile_diffs ?? 0"
          />
        </div>

        <ReconcileInsightSidebar
          :tasks="scopedTasks"
          :high-severity="overview?.metrics.high_severity_diffs ?? 0"
        />
      </section>

      <ReconcileSummaryRow
        :tasks="scopedTasks"
        :overview="overview"
      />
    </section>
  </div>
</template>
