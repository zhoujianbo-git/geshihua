<script setup>
import { ref, nextTick } from "vue";
import SectionBlock from "./SectionBlock.vue";
import { chatKnowledge } from "../api/knowledge.js";

const props = defineProps({
  session: {
    type: Object,
    default: () => ({ name: "admin", role: "系统管理员" })
  }
});

const question = ref("");
const messages = ref([
  {
    role: "assistant",
    content: "您好，我是知识库助手。请输入关于美妆业务的问题，我会基于知识库为您解答。",
    sources: []
  }
]);
const loading = ref(false);
const abortController = ref(null);
const chatContainer = ref(null);

function scrollToBottom() {
  nextTick(() => {
    chatContainer.value?.scrollTo({
      top: chatContainer.value.scrollHeight,
      behavior: "smooth"
    });
  });
}

async function handleSend() {
  const text = question.value.trim();
  if (!text || loading.value) return;

  messages.value.push({ role: "user", content: text, sources: [] });
  question.value = "";
  loading.value = true;
  scrollToBottom();

  abortController.value = new AbortController();

  try {
    const data = await chatKnowledge(text, null, abortController.value.signal);
    const payload = data?.data ?? data;
    const answer = payload?.ai_answer ?? "暂无答案";
    const sources = payload?.reference_docs ?? [];
    messages.value.push({ role: "assistant", content: answer, sources });
  } catch (err) {
    if (err.name !== "AbortError" && err.name !== "CanceledError") {
      messages.value.push({
        role: "assistant",
        content: `请求失败：${err.message}`,
        sources: [],
        isError: true
      });
    }
  } finally {
    loading.value = false;
    abortController.value = null;
    scrollToBottom();
  }
}

function handleStop() {
  abortController.value?.abort();
}
</script>

<template>
  <SectionBlock title="智能问答" subtitle="基于知识库的 RAG 问答，答案会标注引用来源。">
    <div ref="chatContainer" class="chat-container">
      <div
        v-for="(msg, index) in messages"
        :key="index"
        class="chat-message"
        :class="msg.role"
      >
        <div class="chat-bubble" :class="{ error: msg.isError }">
          <pre>{{ msg.content }}</pre>
        </div>

        <div v-if="msg.sources?.length" class="chat-sources">
          <h5>引用来源</h5>
          <ul>
            <li v-for="(source, sIndex) in msg.sources" :key="sIndex">
              {{ source.source_file || source.file || source }}
            </li>
          </ul>
        </div>
      </div>

      <div v-if="loading" class="chat-message assistant">
        <div class="chat-bubble loading">
          <span>思考中...</span>
        </div>
      </div>
    </div>

    <div class="chat-input-bar">
      <input
        v-model="question"
        class="input"
        placeholder="输入问题，按回车发送"
        @keyup.enter="handleSend"
      />
      <button v-if="loading" class="ghost-button" @click="handleStop">
        停止
      </button>
      <button
        class="primary-button"
        :disabled="loading || !question.trim()"
        @click="handleSend"
      >
        发送
      </button>
    </div>
  </SectionBlock>
</template>
