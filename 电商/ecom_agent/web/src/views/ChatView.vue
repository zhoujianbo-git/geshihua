<script setup lang="ts">
import { computed } from "vue";

import ChatAssistSidebar from "@/components/chat/ChatAssistSidebar.vue";
import ChatMetricStrip from "@/components/chat/ChatMetricStrip.vue";
import ChatPageHeader from "@/components/chat/ChatPageHeader.vue";
import ChatThreadPanel from "@/components/chat/ChatThreadPanel.vue";
import ExecutionTimelinePanel from "@/components/chat/ExecutionTimelinePanel.vue";
import { useAgentConversation } from "@/composables/useAgentConversation";
import { useConsoleData } from "@/composables/useConsoleData";

const { overview, agents, healthStatus, loading, refresh } = useConsoleData();
const serviceAgents = computed(() => agents.value.filter((item) => item.id !== "router"));
const {
  messages,
  steps,
  draft,
  sending,
  clearing,
  errorMessage,
  totalDurationMs,
  routedAgentLabel,
  intentLabel,
  submit,
  clearConversation,
  newConversation,
} = useAgentConversation();
const canClear = computed(() => messages.value.length > 1 || steps.value.length > 0);
</script>

<template>
  <div class="view-page chat-reference-view">
    <ChatPageHeader
      :can-clear="canClear"
      :busy="sending || clearing"
      @clear="clearConversation"
      @create="newConversation"
    />

    <ChatMetricStrip
      :agent-count="serviceAgents.length"
      :active-sessions="overview?.service.active_sessions"
      :online="healthStatus === 'online'"
    />

    <section class="chat-reference-workspace">
      <ChatThreadPanel
        v-model:draft="draft"
        :messages="messages"
        :routed-agent-label="routedAgentLabel"
        :sending="sending"
        :error-message="errorMessage"
        @submit="submit()"
      />
      <ExecutionTimelinePanel
        :steps="steps"
        :intent-label="intentLabel"
        :sending="sending"
        :total-duration-ms="totalDurationMs"
      />
      <ChatAssistSidebar
        :agents="serviceAgents"
        :loading="loading"
        @refresh="refresh"
        @prompt="draft = $event"
      />
    </section>
  </div>
</template>
