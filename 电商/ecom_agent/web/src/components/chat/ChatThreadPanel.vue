<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import { Bot, Ellipsis, Image, Paperclip, Pin, Send, Smile, UserRound } from "lucide-vue-next";

import type { ConversationMessage } from "@/composables/useAgentConversation";

const props = defineProps<{
  messages: readonly ConversationMessage[];
  routedAgentLabel: string;
  sending: boolean;
  errorMessage: string;
}>();

const emit = defineEmits<{ submit: [] }>();
const draft = defineModel<string>("draft", { required: true });
const messageList = ref<HTMLElement>();
const fileInput = ref<HTMLInputElement>();
const pinned = ref(false);
const attachmentError = ref("");

function formatMessageTime(value: number): string {
  return new Intl.DateTimeFormat("zh-CN", { hour: "2-digit", minute: "2-digit" }).format(value);
}

watch(
  () => [props.messages.length, props.sending],
  async () => {
    await nextTick();
    if (messageList.value) messageList.value.scrollTop = messageList.value.scrollHeight;
  },
);

async function attachTextFile(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  if (file.size > 100 * 1024) {
    attachmentError.value = "附件不能超过 100 KB";
    return;
  }
  attachmentError.value = "";
  const content = await file.text();
  const attachment = `[附件：${file.name}]\n${content}`;
  draft.value = [draft.value.trim(), attachment].filter(Boolean).join("\n\n");
}

function insertEmoji(value: string): void {
  draft.value += value;
}

function exportConversation(): void {
  const content = props.messages
    .map((message) => `[${formatMessageTime(message.createdAt)}] ${message.role === "user" ? "用户" : message.agent || "Agent"}\n${message.text}`)
    .join("\n\n");
  const url = URL.createObjectURL(new Blob([content], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `agent-conversation-${new Date().toISOString().slice(0, 10)}.txt`;
  link.click();
  URL.revokeObjectURL(url);
}
</script>

<template>
  <section class="panel chat-thread-panel">
    <header class="panel-header chat-thread-header">
      <div><h2>对话线程</h2><span>会话 1</span></div>
      <div class="chat-thread-tools">
        <button type="button" :class="{ active: pinned }" :aria-pressed="pinned" aria-label="置顶当前对话" @click="pinned = !pinned"><Pin :size="14" /></button>
        <button type="button" aria-label="导出当前对话" @click="exportConversation"><Ellipsis :size="17" /></button>
      </div>
    </header>
    <div class="chat-thread-intent">当前会话涉及：<span>{{ routedAgentLabel || "等待识别" }}</span></div>

    <div ref="messageList" class="chat-thread-messages" aria-live="polite">
      <article v-for="message in messages" :key="message.id" class="thread-message" :class="message.role">
        <span v-if="message.role === 'assistant'" class="thread-avatar"><Bot :size="15" /></span>
        <div class="thread-message-content">
          <span v-if="message.agent" class="thread-agent-name">{{ message.agent }}</span>
          <p>{{ message.text }}</p>
          <time>{{ formatMessageTime(message.createdAt) }}</time>
        </div>
        <span v-if="message.role === 'user'" class="thread-avatar user"><UserRound :size="15" /></span>
      </article>
      <article v-if="sending" class="thread-message assistant loading-thread-message">
        <span class="thread-avatar"><Bot :size="15" /></span>
        <div class="thread-message-content"><p><i></i><i></i><i></i></p></div>
      </article>
      <div v-if="!messages.length" class="chat-thread-empty"><Bot :size="23" /><span>输入问题开始新的业务对话</span></div>
    </div>

    <p v-if="errorMessage" class="chat-thread-error" role="alert">{{ errorMessage }}</p>
    <form class="chat-thread-composer" @submit.prevent="emit('submit')">
      <textarea v-model="draft" rows="2" :disabled="sending" placeholder="请输入您的问题，Shift + Enter 换行" @keydown.enter.exact.prevent="emit('submit')"></textarea>
      <div class="chat-thread-compose-footer">
        <div>
          <button type="button" :class="{ error: attachmentError }" :title="attachmentError || '添加文本附件'" aria-label="添加文本附件" @click="fileInput?.click()"><Paperclip :size="15" /></button>
          <button type="button" title="插入表情" aria-label="插入表情" @click="insertEmoji('😊')"><Smile :size="15" /></button>
          <button type="button" disabled title="当前后端仅支持文本对话" aria-label="图片对话暂不支持"><Image :size="15" /></button>
          <input ref="fileInput" class="chat-file-input" type="file" accept=".txt,.md,.csv,.json,text/plain,text/csv,application/json" @change="attachTextFile" />
        </div>
        <button class="thread-send-button" type="submit" aria-label="发送消息" :disabled="!draft.trim() || sending"><Send :size="16" /></button>
      </div>
    </form>
    <footer class="chat-generated-note">内容由 AI 生成，仅供参考，请以实际业务数据为准</footer>
  </section>
</template>
