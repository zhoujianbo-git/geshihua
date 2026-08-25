<script setup lang="ts">
import { computed, ref } from "vue";

import AftersaleInsightSidebar from "@/components/aftersale/AftersaleInsightSidebar.vue";
import AftersaleMetricStrip from "@/components/aftersale/AftersaleMetricStrip.vue";
import AftersalePageHeader from "@/components/aftersale/AftersalePageHeader.vue";
import AftersaleServiceFlow from "@/components/aftersale/AftersaleServiceFlow.vue";
import AftersaleSummaryRow from "@/components/aftersale/AftersaleSummaryRow.vue";
import AftersaleWorkOrderTable from "@/components/aftersale/AftersaleWorkOrderTable.vue";
import { ApiError, decideIntervention } from "@/api";
import { useConsoleData } from "@/composables/useConsoleData";

const { overview, agents, aftersaleTickets, healthStatus, loading, refresh } = useConsoleData();
const today = new Date().toISOString().slice(0, 10);
const startDate = ref(today);
const endDate = ref(today);
const decisionBusy = ref("");
const decisionError = ref("");

function updateStartDate(value: string): void {
  startDate.value = value;
  if (endDate.value < value) endDate.value = value;
}

function updateEndDate(value: string): void {
  endDate.value = value;
  if (startDate.value > value) startDate.value = value;
}

const scopedTickets = computed(() => aftersaleTickets.value.filter((item) => {
  const date = item.created_at.slice(0, 10);
  return date >= startDate.value && date <= endDate.value;
}));
const scopedPending = computed(() => scopedTickets.value.filter((item) => item.status === "pending"));

async function handleDecision(id: string, approved: boolean): Promise<void> {
  decisionBusy.value = id;
  decisionError.value = "";
  try {
    await decideIntervention(id, approved, approved ? "管理台审批通过" : "管理台驳回");
    await refresh();
  } catch (error) {
    decisionError.value = error instanceof ApiError ? error.message : "工单处理失败";
  } finally {
    decisionBusy.value = "";
  }
}
</script>

<template>
  <div class="view-page aftersale-reference-view">
    <AftersalePageHeader
      :loading="loading"
      :start-date="startDate"
      :end-date="endDate"
      :generated-at="overview?.generated_at"
      @refresh="refresh"
      @update:start-date="updateStartDate"
      @update:end-date="updateEndDate"
    />
    <p v-if="decisionError" class="inline-error" role="alert">{{ decisionError }}</p>

    <section class="aftersale-reference-content">
      <section class="aftersale-reference-top">
        <div class="aftersale-reference-main">
          <AftersaleMetricStrip
            :overview="overview"
            :agents="agents"
            :pending="scopedPending"
            :online="healthStatus === 'online'"
          />
          <AftersaleServiceFlow :overview="overview" :agents="agents" :pending="scopedPending" />
          <AftersaleWorkOrderTable
            :tickets="scopedTickets"
            :agents="agents"
            :generated-at="overview?.generated_at"
            :decision-busy="decisionBusy"
            @decision="handleDecision"
          />
        </div>

        <AftersaleInsightSidebar
          :overview="overview"
          :agents="agents"
          :pending="scopedPending"
          :online="healthStatus === 'online'"
        />
      </section>

      <AftersaleSummaryRow :overview="overview" :agents="agents" :tickets="scopedTickets" />
    </section>
  </div>
</template>
