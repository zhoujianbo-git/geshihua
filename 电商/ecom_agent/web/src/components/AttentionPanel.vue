<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { AlertTriangle, CheckCircle2, ChevronRight } from "lucide-vue-next";

import { useConsoleData } from "@/composables/useConsoleData";
import { formatDateTime } from "@/utils/format";

const router = useRouter();
const { overview, differenceTasks } = useConsoleData();

const hasIntervention = computed(() => (overview.value?.pending_interventions.length ?? 0) > 0);
const hasHighRisk = computed(() => (overview.value?.metrics.high_severity_diffs ?? 0) > 0);
const attentionTask = computed(() => differenceTasks.value[0]);

const title = computed(() => {
  if (hasIntervention.value) return overview.value?.pending_interventions[0].reason ?? "存在待处理人工介入";
  if (hasHighRisk.value) return "高优先级对账差异待复核";
  return "暂无需要人工处理的事项";
});

const description = computed(() => {
  if (hasIntervention.value) return "该请求已进入人工介入队列，请及时核查上下文。";
  if (hasHighRisk.value) {
    return attentionTask.value?.result
      ? `${attentionTask.value.platform} 检测到 ${attentionTask.value.result}`
      : "当前对账结果中存在高优先级差异。";
  }
  return "售后审批和风控复核出现后会在这里展示。";
});

function openAttention(): void {
  router.push({ name: hasIntervention.value ? "aftersale" : "reconcile" });
}
</script>

<template>
  <section class="panel attention-panel">
    <header class="panel-header"><h2>需要关注</h2></header>
    <div class="attention-body" :class="{ calm: !hasIntervention && !hasHighRisk }">
      <div class="attention-icon">
        <AlertTriangle v-if="hasIntervention || hasHighRisk" :size="30" />
        <CheckCircle2 v-else :size="30" />
      </div>
      <div class="attention-copy">
        <strong>{{ title }}</strong>
        <p>{{ description }}</p>
      </div>
      <div class="attention-footer">
        <span>更新时间：{{ formatDateTime(overview?.generated_at) }}</span>
        <button v-if="hasIntervention || hasHighRisk" type="button" @click="openAttention">
          去处理<ChevronRight :size="15" />
        </button>
      </div>
    </div>
  </section>
</template>
