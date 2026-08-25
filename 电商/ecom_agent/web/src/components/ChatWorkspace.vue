<script setup lang="ts">
import { computed, ref } from "vue";
import { Bot, Check, Copy, Send, Sparkles, Trash2, UserRound } from "lucide-vue-next";

import { ApiError, deleteSession, sendChat } from "@/api";
import { useConsoleData } from "@/composables/useConsoleData";

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  text: string;
  agent?: string;
};

const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false });

const { refresh } = useConsoleData();
const messages = ref<ChatMessage[]>([]);
const chatInput = ref("");
const sessionId = ref<string>();
const sending = ref(false);
const errorMessage = ref("");
const copied = ref(false);
const clearing = ref(false);
let nextMessageId = 1;

const lastAssistantMessage = computed(() =>
  [...messages.value].reverse().find((item) => item.role === "assistant"),
);

const examples = ["查询订单状态", "咨询退换货政策", "运行数据对账"];

async function submit(): Promise<void> {
  const content = chatInput.value.trim();
  if (!content || sending.value) return;
  messages.value.push({ id: nextMessageId++, role: "user", text: content });
  chatInput.value = "";
  sending.value = true;
  errorMessage.value = "";
  try {
    const response = await sendChat(content, sessionId.value);
    sessionId.value = response.session_id;
    messages.value.push({
      id: nextMessageId++,
      role: "assistant",
      text: response.reply,
      agent: response.routed_agent ?? undefined,
    });
    await refresh();
  } catch (error) {
    errorMessage.value = error instanceof ApiError ? error.message : "对话请求失败";
  } finally {
    sending.value = false;
  }
}

async function clearChat(): Promise<void> {
  const currentSessionId = sessionId.value;
  messages.value = [];
  sessionId.value = undefined;
  errorMessage.value = "";
  copied.value = false;
  if (!currentSessionId) return;
  clearing.value = true;
  try {
    await deleteSession(currentSessionId);
    await refresh();
  } catch (error) {
    errorMessage.value = error instanceof ApiError ? error.message : "后端会话清理失败";
  } finally {
    clearing.value = false;
  }
}

async function copyLastReply(): Promise<void> {
  if (!lastAssistantMessage.value) return;
  try {
    await navigator.clipboard.writeText(lastAssistantMessage.value.text);
    copied.value = true;
    window.setTimeout(() => {
      copied.value = false;
    }, 1500);
  } catch {
    errorMessage.value = "复制失败，请手动选择回复内容";
  }
}
</script>

<template>
  <section class="panel chat-workspace" :class="{ compact }">
    <header class="panel-header">
      <div class="chat-panel-title"><h2>智能对话</h2><span v-if="props.compact" class="chat-online"><i></i>在线</span></div>
      <button class="panel-text-button" type="button" :disabled="!messages.length || sending || clearing" @click="clearChat">
        <Trash2 :size="14" />{{ clearing ? "清理中" : "清空对话" }}
      </button>
    </header>

    <div class="chat-message-list" aria-live="polite">
      <div v-if="!messages.length" class="chat-welcome">
        <span class="assistant-avatar"><Sparkles :size="22" /></span>
        <div class="chat-welcome-copy">
          <strong>{{ props.compact ? "你好，运营同学" : "开始一个业务对话" }}</strong>
          <p>{{ props.compact ? "我是你的 AI 运营助手，可帮你分析数据、处理任务与优化决策。" : "可输入 SKU、订单号、售后问题，或直接发起数据对账。" }}</p>
        </div>
        <div class="example-prompts">
          <button v-for="example in examples" :key="example" type="button" @click="chatInput = example">
            {{ example }}
          </button>
        </div>
        <div v-if="props.compact" class="compact-session-note">
          <span><i></i>当前会话</span>
          <p>发送消息后，系统会自动识别意图并调用对应 Agent。</p>
        </div>
      </div>

      <template v-else>
        <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role">
          <span class="message-avatar">
            <UserRound v-if="message.role === 'user'" :size="18" />
            <Bot v-else :size="18" />
          </span>
          <div>
            <span v-if="message.agent" class="message-agent">{{ message.agent }}</span>
            <p>{{ message.text }}</p>
          </div>
        </article>
        <article v-if="sending" class="chat-message assistant loading-message">
          <span class="message-avatar"><Bot :size="18" /></span>
          <p><i></i><i></i><i></i></p>
        </article>
      </template>
    </div>

    <div v-if="lastAssistantMessage" class="chat-toolbar">
      <button type="button" @click="copyLastReply">
        <Check v-if="copied" :size="14" /><Copy v-else :size="14" />{{ copied ? "已复制" : "复制回复" }}
      </button>
    </div>

    <p v-if="errorMessage" class="chat-error" role="alert">{{ errorMessage }}</p>

    <form class="chat-composer" @submit.prevent="submit">
      <textarea
        v-model="chatInput"
        rows="1"
        :disabled="sending"
        placeholder="请输入您的问题，Shift + Enter 换行"
        @keydown.enter.exact.prevent="submit"
      ></textarea>
      <button type="submit" aria-label="发送对话" :disabled="!chatInput.trim() || sending">
        <Send :size="17" />
      </button>
    </form>
  </section>
</template>
