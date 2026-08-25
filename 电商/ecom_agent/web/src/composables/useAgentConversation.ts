import { computed, ref } from "vue";

import { ApiError, deleteSession, sendChat } from "@/api";
import { useConsoleData } from "@/composables/useConsoleData";

export type ConversationMessage = {
  id: number;
  role: "user" | "assistant";
  text: string;
  agent?: string;
  createdAt: number;
};

export type ExecutionStep = {
  id: number;
  title: string;
  description: string;
  detail: string;
  createdAt: number;
  durationMs?: number;
  status?: "success" | "error";
};

const agentLabels: Record<string, string> = {
  guide: "导购 Agent",
  order_query: "订单 Agent",
  aftersale: "售后 Agent",
  risk_control: "风控 Agent",
  sync: "同步 Agent",
  end: "结束会话",
};

const intentLabels: Record<string, string> = {
  guide: "商品咨询与知识问答",
  order_query: "订单状态与物流查询",
  aftersale: "售后服务与人工审批",
  risk_control: "订单风险复核",
  sync: "数据同步与对账",
  end: "结束会话",
};

function welcomeMessage(id: number): ConversationMessage {
  return {
    id,
    role: "assistant",
    text: "你好，我是智能对话助手。你可以查询订单、咨询退换货政策，或运行数据对账。",
    agent: "Router Agent",
    createdAt: Date.now(),
  };
}

export function useAgentConversation() {
  const { refresh } = useConsoleData();
  const messages = ref<ConversationMessage[]>([welcomeMessage(1)]);
  const steps = ref<ExecutionStep[]>([]);
  const draft = ref("");
  const sessionId = ref<string>();
  const routedAgent = ref("");
  const sending = ref(false);
  const clearing = ref(false);
  const errorMessage = ref("");
  const totalDurationMs = ref(0);
  let nextMessageId = 2;
  let nextStepId = 1;

  const routedAgentLabel = computed(() => agentLabels[routedAgent.value] ?? routedAgent.value);
  const intentLabel = computed(() => intentLabels[routedAgent.value] ?? "等待识别意图");

  function resetState(includeWelcome: boolean): void {
    messages.value = includeWelcome ? [welcomeMessage(nextMessageId++)] : [];
    steps.value = [];
    draft.value = "";
    sessionId.value = undefined;
    routedAgent.value = "";
    errorMessage.value = "";
    totalDurationMs.value = 0;
  }

  async function submit(content?: string): Promise<void> {
    const text = (content ?? draft.value).trim();
    if (!text || sending.value) return;

    const requestStartedAt = performance.now();
    const createdAt = Date.now();
    messages.value.push({ id: nextMessageId++, role: "user", text, createdAt });
    draft.value = "";
    steps.value = [
      {
        id: nextStepId++,
        title: "消息接收",
        description: "ChatService 已接收本轮用户消息",
        detail: sessionId.value ? `继续会话 ${sessionId.value}` : "正在创建新会话",
        createdAt,
      },
    ];
    routedAgent.value = "";
    sending.value = true;
    errorMessage.value = "";

    try {
      const response = await sendChat(text, sessionId.value);
      const finishedAt = Date.now();
      const duration = Math.max(1, Math.round(performance.now() - requestStartedAt));
      sessionId.value = response.session_id;
      routedAgent.value = response.routed_agent ?? "";
      totalDurationMs.value = duration;
      messages.value.push({
        id: nextMessageId++,
        role: "assistant",
        text: response.reply,
        agent: routedAgentLabel.value || "业务 Agent",
        createdAt: finishedAt,
      });
      steps.value.push(
        {
          id: nextStepId++,
          title: "Router Agent",
          description: "识别用户意图并选择业务 Agent",
          detail: `路由结果：${routedAgentLabel.value || "未返回路由标签"}`,
          createdAt: finishedAt,
        },
        {
          id: nextStepId++,
          title: routedAgentLabel.value || "业务 Agent",
          description: "执行业务处理并生成结果",
          detail: `后端返回 ${response.reply.length} 个字符`,
          createdAt: finishedAt,
        },
        {
          id: nextStepId++,
          title: "结果返回",
          description: "保存会话状态并返回当前入口",
          detail: `会话：${response.session_id}`,
          createdAt: finishedAt,
          durationMs: duration,
        },
      );
      await refresh();
    } catch (error) {
      errorMessage.value = error instanceof ApiError ? error.message : "对话请求失败";
      steps.value.push({
        id: nextStepId++,
        title: "执行失败",
        description: "本轮消息未能完成处理",
        detail: errorMessage.value,
        createdAt: Date.now(),
        status: "error",
      });
    } finally {
      sending.value = false;
    }
  }

  async function replaceConversation(includeWelcome: boolean): Promise<void> {
    if (sending.value || clearing.value) return;
    const currentSessionId = sessionId.value;
    resetState(includeWelcome);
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

  return {
    messages,
    steps,
    draft,
    sessionId,
    sending,
    clearing,
    errorMessage,
    totalDurationMs,
    routedAgentLabel,
    intentLabel,
    submit,
    clearConversation: () => replaceConversation(false),
    newConversation: () => replaceConversation(true),
  };
}
