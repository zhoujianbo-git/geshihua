<script setup>
import { ref, nextTick, inject, computed, onMounted, watch } from "vue";
import { useRouter } from "vue-router";
import { marked } from "marked";
import { chatKnowledge, chatKnowledgeStream } from "../api/knowledge.js";
import { roleChatConfig } from "../data/mockData";

// 配置 marked：禁用 GFM 换行（避免单换行变 <br>），允许简单格式
marked.setOptions({
  breaks: true,
  gfm: true,
});

function renderMarkdown(text) {
  if (!text) return "";
  // 渲染 Markdown 为 HTML
  return marked.parse(text);
}

const session = inject("session");
const router = useRouter();

// 当前角色的问答配置
const chatConfig = computed(() => roleChatConfig[session?.role] || roleChatConfig["管理员"]);
const roleActions = computed(() => chatConfig.value.actions || []);

const question = ref("");
const messages = ref([
  {
    role: "assistant",
    content: "",
    sources: [],
    feedback: null,
    isWelcome: true,
    timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
  }
]);
const loading = ref(false);
const abortController = ref(null);
const chatContainer = ref(null);

const searchMode = ref("normal");
const selectedCategory = ref("");

const feedbackModal = ref(null);
const feedbackMsgIndex = ref(-1);
const feedbackReason = ref("");

const exportMenuOpen = ref(false);

const userName = computed(() => session?.name || "用户");
const isAdmin = computed(() => session?.role === "管理员");
const chatStorageKey = computed(() => `beauty_chat_messages_${session?.role || "default"}`);

function defaultMessages() {
  return [
    {
      role: "assistant",
      content: "",
      sources: [],
      feedback: null,
      isWelcome: true,
      timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
    }
  ];
}

onMounted(() => {
  try {
    const saved = JSON.parse(localStorage.getItem(chatStorageKey.value) || "[]");
    if (Array.isArray(saved) && saved.length) {
      messages.value = saved;
      scrollToBottom();
    }
  } catch {
    messages.value = defaultMessages();
  }
});

watch(messages, (value) => {
  localStorage.setItem(chatStorageKey.value, JSON.stringify(value.slice(-80)));
}, { deep: true });

function scrollToBottom() {
  nextTick(() => {
    chatContainer.value?.scrollTo({
      top: chatContainer.value.scrollHeight,
      behavior: "smooth"
    });
  });
}

function deleteMessage(index) {
  if (confirm("确定删除这条消息吗？")) {
    messages.value.splice(index, 1);
  }
}

function clearAllMessages() {
  if (confirm("确定清空所有对话记录吗？此操作不可恢复。")) {
    messages.value = defaultMessages();
    localStorage.removeItem(chatStorageKey.value);
  }
}

async function handleSend() {
  const text = question.value.trim();
  if (!text || loading.value) return;

  messages.value.push({ role: "user", content: text, sources: [], feedback: null, timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" }) });
  question.value = "";
  loading.value = true;
  scrollToBottom();

  abortController.value = new AbortController();

  // 流式填充：第一个 token 到达时才创建 assistant 消息
  let msgIndex = -1;

  try {
    await chatKnowledgeStream(
      text,
      // onToken: 逐字追加
      (token) => {
        if (msgIndex === -1) {
          // 第一个 token，创建 assistant 消息
          messages.value.push({
            role: "assistant",
            content: "",
            sources: [],
            feedback: null,
            timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
          });
          msgIndex = messages.value.length - 1;
          loading.value = false;  // 隐藏 typing 指示器
        }
        messages.value[msgIndex].content += token;
        scrollToBottom();
      },
      // onSources: 设置引用来源
      (sources) => {
        if (msgIndex >= 0) messages.value[msgIndex].sources = sources || [];
      },
      // onDone: 完成
      () => {},
      // onError: 错误处理
      (errMsg) => {
        if (msgIndex === -1) {
          messages.value.push({
            role: "assistant",
            content: "",
            sources: [],
            feedback: null,
            isError: true,
            errorMsg: errMsg || "知识库问答暂时没有返回内容，请检查知识Agent服务或登录状态。",
            timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
          });
          msgIndex = messages.value.length - 1;
          loading.value = false;
        } else {
          messages.value[msgIndex].isError = true;
          messages.value[msgIndex].errorMsg = errMsg;
        }
        scrollToBottom();
      },
      abortController.value.signal,
      searchMode.value === "precise" ? selectedCategory.value || null : null
    );
  } catch (err) {
    if (err.name !== "AbortError" && err.name !== "CanceledError") {
      if (msgIndex === -1) {
        // 没有任何 token，显示错误消息
        messages.value.push({
          role: "assistant",
          content: "",
          sources: [],
          feedback: null,
          isError: true,
          errorMsg: err.message,
          timestamp: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
        });
      }
    }
  } finally {
    loading.value = false;
    abortController.value = null;
    scrollToBottom();
  }
}

function handleRetry(index) {
  const msg = messages.value[index];
  if (!msg) return;
  messages.value.splice(index, 1);
  question.value = msg.content || "";
  handleSend();
}

function handleStop() {
  abortController.value?.abort();
}

function fillKeyword(kw) {
  question.value = kw;
}

function handleAction(action) {
  if (action.type === "navigate") {
    router.push(action.target);
  } else if (action.type === "question") {
    question.value = action.question;
    handleSend();
  }
}

function openFeedback(index) {
  feedbackMsgIndex.value = index;
  feedbackReason.value = "";
  feedbackModal.value = true;
}

function submitFeedback() {
  if (feedbackMsgIndex.value >= 0 && feedbackReason.value) {
    messages.value[feedbackMsgIndex.value].feedback = feedbackReason.value;
  }
  feedbackModal.value = null;
  feedbackMsgIndex.value = -1;
  feedbackReason.value = "";
}

function closeFeedback() {
  feedbackModal.value = null;
  feedbackMsgIndex.value = -1;
  feedbackReason.value = "";
}

function toggleExportMenu() {
  exportMenuOpen.value = !exportMenuOpen.value;
}

function exportAsMarkdown() {
  exportMenuOpen.value = false;
  let md = `# 智能问答会话记录\n\n`;
  md += `导出时间：${new Date().toLocaleString("zh-CN")}\n`;
  md += `角色：${session?.name || "用户"} (${session?.role || "员工"})\n\n---\n\n`;
  messages.value.forEach((msg) => {
    const prefix = msg.role === "user" ? "## 用户提问" : "## AI 回答";
    md += `${prefix}\n\n${msg.content}\n\n`;
    if (msg.sources?.length) {
      md += "**引用来源：**\n\n";
      msg.sources.forEach((s) => {
        md += `- ${s.source_file || s.file || s}\n`;
      });
      md += "\n";
    }
    if (msg.feedback) {
      md += `**反馈：** ${msg.feedback}\n\n`;
    }
  });

  const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `chat_export_${Date.now()}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

function exportAsPDF() {
  exportMenuOpen.value = false;
  const printContent = messages.value
    .map((msg) => {
      const role = msg.role === "user" ? "用户" : "AI";
      let html = `<div style="margin-bottom:16px;padding:12px;border-radius:8px;background:${msg.role === "user" ? "#e8f5f3" : "#f5f5f5"}">`;
      html += `<strong>${role}：</strong><p style="margin:4px 0;white-space:pre-wrap">${msg.content}</p>`;
      if (msg.sources?.length) {
        html += `<small style="color:#666">引用：${msg.sources.map((s) => s.source_file || s.file || s).join(", ")}</small>`;
      }
      if (msg.feedback) {
        html += `<br><small style="color:#c45757">反馈：${msg.feedback}</small>`;
      }
      html += `</div>`;
      return html;
    })
    .join("");

  const win = window.open("", "_blank");
  win.document.write(`
    <html><head><title>会话导出</title>
    <style>body{font-family:"Microsoft YaHei",sans-serif;padding:24px;max-width:800px;margin:0 auto}h1{color:#14786c}</style>
    </head><body>
    <h1>智能问答会话记录</h1>
    <p>导出时间：${new Date().toLocaleString("zh-CN")} | 角色：${session?.name || "用户"}</p>
    <hr>
    ${printContent}
    </body></html>
  `);
  win.document.close();
  win.print();
}

function exportSingleMessage(index) {
  exportMenuOpen.value = false;
  const msg = messages.value[index];
  if (!msg) return;
  const role = msg.role === "user" ? "用户" : "AI";
  const md = `# ${role}消息\n\n${msg.content}\n\n${msg.sources?.length ? "**引用来源：**\n" + msg.sources.map((s) => `- ${s.source_file || s.file || s}`).join("\n") : ""}`;
  const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `message_${index}_${Date.now()}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

const quickKeywords = computed(() => chatConfig.value.quickKeywords || []);

const categoryOptions = [
  "platform_rules",
  "compliance_docs",
  "product_selection",
  "marketing_strategy",
  "pricing_strategy",
  "logistics_rules",
  "customer_service_faq",
  "procurement_inventory",
  "operation_sop",
  "packaging_design",
  "brand_strategy"
];

const categoryLabels = {
  platform_rules: "平台规则",
  compliance_docs: "合规文档",
  product_selection: "选品策略",
  marketing_strategy: "营销策略",
  pricing_strategy: "定价策略",
  logistics_rules: "物流规则",
  customer_service_faq: "客服FAQ",
  procurement_inventory: "采购库存",
  operation_sop: "运营SOP",
  packaging_design: "包装设计",
  brand_strategy: "品牌策略"
};
</script>

<template>
  <div class="chat-page">
    <div class="chat-header">
      <div class="chat-header-left">
        <div class="ai-avatar-large">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 2L2 7l10 5 10-5-10-5z"/>
            <path d="M2 17l10 5 10-5"/>
            <path d="M2 12l10 5 10-5"/>
          </svg>
        </div>
        <div>
          <h2>{{ chatConfig.title }}</h2>
          <p>{{ chatConfig.subtitle }}</p>
        </div>
      </div>
      <div class="chat-header-actions">
        <div class="export-dropdown">
          <button class="ghost-button" @click="toggleExportMenu">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            导出会话
          </button>
          <button class="ghost-button btn-danger" @click="clearAllMessages">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="3 6 5 6 21 6"/>
              <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
              <line x1="10" y1="11" x2="10" y2="17"/>
              <line x1="14" y1="11" x2="14" y2="17"/>
            </svg>
            清空对话
          </button>
          <div v-if="exportMenuOpen" class="export-menu">
            <button class="export-menu-item" @click="exportAsMarkdown">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
                <line x1="16" y1="13" x2="8" y2="13"/>
                <line x1="16" y1="17" x2="8" y2="17"/>
                <polyline points="10 9 9 9 8 9"/>
              </svg>
              导出为 Markdown
            </button>
            <button class="export-menu-item" @click="exportAsPDF">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
                <line x1="16" y1="13" x2="8" y2="13"/>
                <line x1="16" y1="17" x2="8" y2="17"/>
              </svg>
              导出为 PDF
            </button>
          </div>
        </div>
      </div>
    </div>

    <div class="chat-body">
      <div ref="chatContainer" class="chat-messages">
        <div
          v-for="(msg, index) in messages"
          :key="index"
          class="chat-msg-row"
          :class="msg.role"
        >
          <div v-if="msg.role === 'assistant'" class="avatar assistant-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>

          <div class="chat-msg-content">
            <template v-if="!msg.isError">
              <div class="chat-bubble" :class="{ 'markdown-body': msg.role === 'assistant' }">
                <div v-if="msg.isWelcome">{{ chatConfig.welcome }}</div>
                <div v-else-if="msg.role === 'assistant'" v-html="renderMarkdown(msg.content)"></div>
                <div v-else>{{ msg.content }}</div>
              </div>

              <div class="message-timestamp">{{ msg.timestamp }}</div>

              <div v-if="msg.sources?.length" class="chat-sources">
                <h5>引用来源</h5>
                <ul>
                  <li v-for="(source, sIndex) in msg.sources" :key="sIndex">
                    {{ source.source_file || source.file || source }}
                  </li>
                </ul>
              </div>

              <div v-if="msg.role === 'assistant' && !msg.feedback && !msg.isWelcome" class="feedback-bar">
                <button class="feedback-btn" @click="messages[index].feedback = 'useful'">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3H14z"/>
                    <path d="M7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3"/>
                  </svg>
                  有用
                </button>
                <button class="feedback-btn feedback-btn-bad" @click="openFeedback(index)">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M10 15v4a3 3 0 003 3l4-9V2H5.72a2 2 0 00-2 1.7l-1.38 9a2 2 0 002 2.3H10z"/>
                    <path d="M17 2h3a2 2 0 012 2v7a2 2 0 01-2 2h-3"/>
                  </svg>
                  回答错误
                </button>
              </div>

              <div v-if="msg.feedback" class="feedback-submitted">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
                反馈已提交：{{ msg.feedback === "useful" ? "有用" : msg.feedback }}
              </div>
            </template>

            <template v-else>
              <div class="chat-bubble error">
                <div class="error-icon">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/>
                    <line x1="12" y1="8" x2="12" y2="12"/>
                    <line x1="12" y1="16" x2="12.01" y2="16"/>
                  </svg>
                </div>
                <div class="error-content">
                  <strong>请求失败</strong>
                  <p>{{ msg.errorMsg || "网络连接异常，请检查后端服务是否启动" }}</p>
                  <button class="retry-btn" @click="handleRetry(index)">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="23 4 23 10 17 10"/>
                      <path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
                    </svg>
                    重试
                  </button>
                </div>
              </div>
              <div class="message-timestamp">{{ msg.timestamp }}</div>
            </template>

            <div v-if="!msg.isWelcome" class="msg-actions">
              <button v-if="msg.role === 'assistant' && !msg.isError" class="msg-action-btn" @click="exportSingleMessage(index)" title="导出此条消息">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                  <polyline points="7 10 12 15 17 10"/>
                  <line x1="12" y1="15" x2="12" y2="3"/>
                </svg>
              </button>
              <button class="msg-action-btn msg-delete-btn" @click="deleteMessage(index)" title="删除此条消息">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="3 6 5 6 21 6"/>
                  <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
                </svg>
              </button>
            </div>
          </div>

          <div v-if="msg.role === 'user'" class="avatar user-avatar">
            <span>{{ userName.charAt(0) }}</span>
          </div>
        </div>

        <div v-if="loading" class="chat-msg-row assistant">
          <div class="avatar assistant-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>
          <div class="chat-msg-content">
            <div class="chat-bubble loading">
              <div class="typing-indicator">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 角色特色操作按钮 -->
      <div v-if="roleActions.length" class="role-actions-bar">
        <button
          v-for="action in roleActions"
          :key="action.label"
          class="role-action-btn"
          @click="handleAction(action)"
        >
          <span class="action-icon">{{ action.icon }}</span>
          <div class="action-text">
            <strong>{{ action.label }}</strong>
            <small>{{ action.desc }}</small>
          </div>
        </button>
      </div>

      <div class="quick-keywords">
        <button
          v-for="kw in quickKeywords"
          :key="kw"
          class="keyword-chip"
          @click="fillKeyword(kw)"
        >
          {{ kw }}
        </button>
      </div>

      <div v-if="isAdmin" class="search-mode-bar">
        <div class="mode-toggle">
          <button
            class="mode-btn"
            :class="{ active: searchMode === 'normal' }"
            @click="searchMode = 'normal'"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="11" cy="11" r="8"/>
              <line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
            普通模式
          </button>
          <button
            class="mode-btn"
            :class="{ active: searchMode === 'precise' }"
            @click="searchMode = 'precise'"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
            </svg>
            精准检索
          </button>
        </div>
        <div v-if="searchMode === 'precise'" class="category-selector">
          <label>指定文档分类：</label>
          <select v-model="selectedCategory">
            <option value="">全部分类</option>
            <option v-for="cat in categoryOptions" :key="cat" :value="cat">
              {{ categoryLabels[cat] || cat }}
            </option>
          </select>
        </div>
      </div>

      <div class="chat-input-area">
        <input
          v-model="question"
          class="chat-input"
          placeholder="输入业务问题，按回车发送..."
          @keyup.enter="handleSend"
        />
        <button v-if="loading" class="btn-stop" @click="handleStop">
          停止
        </button>
        <button
          class="btn-send"
          :disabled="loading || !question.trim()"
          @click="handleSend"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="22" y1="2" x2="11" y2="13"/>
            <polygon points="22 2 15 22 11 13 2 9 22 2"/>
          </svg>
          发送
        </button>
      </div>
    </div>

    <div v-if="feedbackModal" class="modal-overlay" @click.self="closeFeedback">
      <div class="modal-box">
        <div class="modal-header">
          <h3>反馈回答问题</h3>
          <button class="modal-close" @click="closeFeedback">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/>
              <line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
        <div class="modal-body">
          <p class="modal-desc">请选择回答错误的原因：</p>
          <div class="feedback-options">
            <label class="feedback-option">
              <input type="radio" name="feedback-reason" value="版本规则冲突" v-model="feedbackReason" />
              <span>版本规则冲突</span>
            </label>
            <label class="feedback-option">
              <input type="radio" name="feedback-reason" value="检索内容无关" v-model="feedbackReason" />
              <span>检索内容无关</span>
            </label>
            <label class="feedback-option">
              <input type="radio" name="feedback-reason" value="数据无权限" v-model="feedbackReason" />
              <span>数据无权限</span>
            </label>
            <label class="feedback-option">
              <input type="radio" name="feedback-reason" value="答案错误" v-model="feedbackReason" />
              <span>答案错误</span>
            </label>
          </div>
        </div>
        <div class="modal-footer">
          <button class="ghost-button" @click="closeFeedback">取消</button>
          <button class="primary-button" :disabled="!feedbackReason" @click="submitFeedback">
            提交反馈
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.btn-danger {
  color: #c45757;
  border-color: #c45757;
}
.btn-danger:hover {
  background: #fef2f2;
}
.msg-actions {
  display: flex;
  gap: 4px;
  margin-top: 4px;
}
.msg-action-btn {
  background: none;
  border: none;
  cursor: pointer;
  padding: 2px 4px;
  border-radius: 4px;
  color: #999;
  display: flex;
  align-items: center;
}
.msg-action-btn:hover {
  background: #f0f0f0;
  color: #333;
}
.msg-delete-btn:hover {
  color: #c45757;
}

.role-actions-bar {
  display: flex;
  gap: 8px;
  padding: 12px 24px;
  border-top: 1px solid var(--line-soft);
  background: rgba(255, 255, 255, 0.4);
  flex-wrap: wrap;
}
.role-action-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.85);
  cursor: pointer;
  transition: all 160ms ease;
  text-align: left;
}
.role-action-btn:hover {
  background: #fff;
  border-color: rgba(20, 120, 108, 0.3);
  box-shadow: var(--shadow);
}
.action-icon {
  font-size: 20px;
  flex-shrink: 0;
}
.action-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.action-text strong {
  font-size: 13px;
}
.action-text small {
  font-size: 11px;
  color: var(--muted);
}

/* Markdown 渲染样式 */
.markdown-body :deep(p) {
  margin: 4px 0;
  line-height: 1.7;
}
.markdown-body :deep(strong) {
  font-weight: 700;
  color: #1e293b;
}
.markdown-body :deep(em) {
  font-style: italic;
  color: #475569;
}
.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  margin: 6px 0;
  padding-left: 20px;
}
.markdown-body :deep(li) {
  margin: 3px 0;
  line-height: 1.6;
}
.markdown-body :deep(h1),
.markdown-body :deep(h2),
.markdown-body :deep(h3),
.markdown-body :deep(h4) {
  margin: 8px 0 4px;
  font-weight: 700;
  color: #1e293b;
}
.markdown-body :deep(h1) { font-size: 18px; }
.markdown-body :deep(h2) { font-size: 16px; }
.markdown-body :deep(h3) { font-size: 15px; }
.markdown-body :deep(h4) { font-size: 14px; }
.markdown-body :deep(code) {
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12px;
  font-family: 'Consolas', 'Monaco', monospace;
}
.markdown-body :deep(pre) {
  background: #1e293b;
  color: #e2e8f0;
  padding: 12px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 8px 0;
}
.markdown-body :deep(pre code) {
  background: none;
  padding: 0;
  color: inherit;
}
.markdown-body :deep(blockquote) {
  border-left: 3px solid #14786c;
  padding-left: 12px;
  margin: 8px 0;
  color: #64748b;
}
.markdown-body :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin: 8px 0;
  font-size: 13px;
}
.markdown-body :deep(th),
.markdown-body :deep(td) {
  border: 1px solid #e2e8f0;
  padding: 6px 10px;
  text-align: left;
}
.markdown-body :deep(th) {
  background: #f8fafc;
  font-weight: 600;
}
.markdown-body :deep(hr) {
  border: none;
  border-top: 1px solid #e2e8f0;
  margin: 12px 0;
}
.markdown-body :deep(a) {
  color: #2563eb;
  text-decoration: underline;
}
</style>
