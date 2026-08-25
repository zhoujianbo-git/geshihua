// 简历生成脚本 —— Template A：左侧栏（深蓝灰）+ 右侧栏（蓝色条标题）
// 技术岗 AI 方向：深蓝紫侧栏 #1A1F36 + 紫罗兰 accent #667eea
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, AlignmentType, VerticalAlign,
  HeightRule, TabStopType, HeadingLevel, PageNumber,
} = require("docx");
const fs = require("fs");

const S = {
  bg: "1A1F36",
  text: "D8E2E8",
  label: "8BA0AD",
  accent: "667eea",
  title: "1A2D38",
  body: "2C3E4A",
  sec: "6B8592",
};
const c = (hex) => hex.replace("#", "");
const NB = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const allNoBorders = { top: NB, bottom: NB, left: NB, right: NB, insideHorizontal: NB, insideVertical: NB };

// ---- 左侧栏组件 ----
function sideLabel(text) {
  return new Paragraph({
    spacing: { before: 280, after: 80, line: 276 },
    children: [new TextRun({ text, size: 18, bold: true, color: c(S.label), font: "SimHei" })],
  });
}

function sideDivider() {
  return new Paragraph({
    spacing: { before: 40, after: 40, line: 276 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: c(S.label), space: 1 } },
    children: [new TextRun({ text: "", size: 2, color: c(S.bg) })],
  });
}

function sideText(text, opts = {}) {
  return new Paragraph({
    spacing: { before: 40, after: 40, line: 276 },
    children: [new TextRun({
      text, size: opts.size || 18, color: c(opts.color || S.text),
      font: "Microsoft YaHei",
    })],
  });
}

function skillRating(name, level, details) {
  const filled = "●".repeat(level) + "○".repeat(5 - level);
  return new Paragraph({
    spacing: { before: 50, after: 50, line: 276 },
    children: [
      new TextRun({ text: name + "  ", size: 18, bold: true, color: c(S.text), font: "Microsoft YaHei" }),
      new TextRun({ text: filled + "  ", size: 13, color: c(S.accent) }),
      new TextRun({ text: details || "", size: 16, color: c(S.label) }),
    ],
  });
}

function buildSidebar() {
  return [
    // 姓名 + 意向
    new Paragraph({ spacing: { before: 100, after: 60, line: 276 },
      children: [new TextRun({ text: "周建波", size: 44, bold: true, color: "FFFFFF", font: "SimHei" })] }),
    new Paragraph({ spacing: { before: 0, after: 280, line: 276 },
      children: [new TextRun({ text: "AI Agent 开发工程师", size: 22, color: c(S.accent), font: "Microsoft YaHei" })] }),

    sideDivider(),
    sideLabel("基本信息"),
    sideText("电话  18978701373"),
    sideText("邮箱  3258474135@qq.com"),
    sideText("学历  本科"),

    sideDivider(),
    sideLabel("教育背景"),
    sideText("2022.09 - 2026.06"),
    sideText("桂林电子科技大学"),
    sideText("信息管理与信息系统 / 本科"),
    sideText("年级前 30%", { color: S.label }),

    sideDivider(),
    sideLabel("专业技能"),
    skillRating("LangGraph", 4, "多 Agent 编排"),
    skillRating("MCP 协议", 4, "工具调度/熔断/缓存"),
    skillRating("Python", 4, "asyncio/异步"),
    skillRating("FastAPI", 4, "路由/中间件/WS"),
    skillRating("RAG", 3, "向量+BM25+rerank"),
    skillRating("飞书开放平台", 3, "长连接/审批/webhook"),
    skillRating("n8n", 3, "工作流自动化"),
    skillRating("Vue3/TS", 3, "前端联调"),

    sideDivider(),
    sideLabel("技能证书"),
    sideText("2025  蓝桥杯 Java 省二"),
    sideText("2025  计算机三级"),
  ];
}

// ---- 右侧栏组件 ----
function sectionHeading(zh, en) {
  return new Table({
    columnWidths: [7600],
    borders: allNoBorders,
    rows: [new TableRow({
      cantSplit: true,
      children: [new TableCell({
        shading: { fill: c(S.accent), type: ShadingType.CLEAR },
        margins: { top: 50, bottom: 50, left: 200, right: 100 },
        children: [new Paragraph({
          spacing: { line: 276 },
          children: [
            new TextRun({ text: zh + "  ", size: 22, bold: true, color: "FFFFFF", font: "SimHei" }),
            new TextRun({ text: en, size: 18, color: "D0D4F5", font: "Times New Roman", italics: true }),
          ],
        })],
      })],
    })],
  });
}

function entryHeader(left, mid, right) {
  return new Paragraph({
    spacing: { before: 140, after: 40, line: 276 },
    tabStops: [{ type: TabStopType.RIGHT, position: 7400 }],
    children: [
      new TextRun({ text: left, size: 22, bold: true, color: c(S.title), font: "Microsoft YaHei" }),
      new TextRun({ text: "    " + (mid || ""), size: 20, color: c(S.accent), font: "Microsoft YaHei" }),
      new TextRun({ text: "\t" + (right || ""), size: 17, color: c(S.sec), font: "Microsoft YaHei" }),
    ],
  });
}

function stackLine(text) {
  return new Paragraph({
    spacing: { before: 30, after: 30, line: 276 },
    children: [
      new TextRun({ text: "技术栈：", size: 18, bold: true, color: c(S.sec), font: "Microsoft YaHei" }),
      new TextRun({ text, size: 18, color: c(S.body), font: "Microsoft YaHei" }),
    ],
  });
}

function descLine(text) {
  return new Paragraph({
    spacing: { before: 30, after: 30, line: 276 },
    children: [
      new TextRun({ text: "项目描述：", size: 18, bold: true, color: c(S.sec), font: "Microsoft YaHei" }),
      new TextRun({ text, size: 18, color: c(S.body), font: "Microsoft YaHei" }),
    ],
  });
}

function dutyTitle() {
  return new Paragraph({
    spacing: { before: 40, after: 30, line: 276 },
    children: [new TextRun({ text: "核心职责与成果：", size: 18, bold: true, color: c(S.title), font: "Microsoft YaHei" })],
  });
}

function bullet(text) {
  return new Paragraph({
    spacing: { before: 30, after: 30, line: 276 },
    indent: { left: 200, hanging: 200 },
    children: [
      new TextRun({ text: "▸ ", size: 18, color: c(S.accent), font: "Microsoft YaHei" }),
      new TextRun({ text, size: 18, color: c(S.body), font: "Microsoft YaHei" }),
    ],
  });
}

// ---- 右侧栏内容 ----
function buildBody() {
  const out = [];

  // 工作经历
  out.push(sectionHeading("工作经历", "Work Experience"));
  out.push(entryHeader("跨境电商 AI Agent 工作台", "AI Agent 开发", "2025.06 - 至今"));
  out.push(stackLine("LangGraph + MCP + FastAPI + Python + Vue3/TypeScript + ChromaDB + 飞书开放平台 + n8n"));
  out.push(descLine("面向跨境电商运营场景的 AI Agent 系统，覆盖客服咨询、订单查询、售后审批、风控复核、跨境数据同步对账全链路，以对话驱动业务，打通飞书机器人、n8n 工作流与多平台数据采集，实现运营数据自动对账与异常告警推送。"));
  out.push(dutyTitle());
  out.push(bullet("主导同步 Agent 设计与开发：独立负责 SyncAgent 的三类能力设计（触发采集 / 数据查询 / 异常解释），通过 3 级优先级 action 推断（LLM 显式 > 承接推断 > 兜底）支持多轮对话承接；触发型采用 HumanInLoop 人工介入 + n8n 工作流异步采集 Amazon/TikTok/GoogleAds/ERP 四平台数据，回调后跑对账引擎（订单 vs 支付 + 广告 ROAS 双规则）并按天幂等落库 SQLite，修复 5 个闭环断裂点（业务数据不落库 / 风控挂死 / 审批误判 / 密钥泄露 / 意图误判），结果按原对话通道主动推送飞书私聊 / 群聊原窗口，用户无需轮询；"));
  out.push(bullet("参与多 Agent 协作编排：基于 LangGraph 状态图编排路由 Agent 与客服 / 订单 / 售后 / 风控 / 同步 5 个业务 Agent，通过 MCP 调度中心统一管理 order/goods/n8n/rag 四个 stdio 子进程工具（含熔断器 + LRU 缓存 + ACL 隔离），协助优化 LLM 结构化意图识别与强信号词护栏，稳定召回核心对账能力；"));
  out.push(bullet("支持 RAG 与飞书集成联调：配合实现向量 + BM25 混合检索 + rerank 的 RAG 链路，并对接飞书开放平台（机器人 wss 长连接、审批发起与事件回流、异步结果推回原窗口），解决跨事件循环任务投递、群聊 @ 触发等工程难题，保障同步 Agent 结果推送链路畅通。"));

  // 项目经历
  out.push(sectionHeading("项目经历", "Projects"));
  out.push(entryHeader("多智能体采购补货 Agent 系统", "AI Agent 开发", "2025.03 - 2025.6"));
  out.push(stackLine("Python + LangGraph + LangChain + n8n + RAG + 飞书开放平台 + RabbitMQ + Redis-Stack + 向量数据库"));
  out.push(descLine("基于 Python 与 LangGraph+LangChain 搭建多智能体架构，拆分为多独立业务 Agent 实现业务解耦与协同作业；通过 n8n 工作流引擎编排业务流程，结合 RAG 知识检索与大模型能力，实现从飞书表格实时获取数据、AI 分析、人工审核到第三方通知的全链路自动化。"));
  out.push(dutyTitle());
  out.push(bullet("知识库智能问答搭建：基于 LangGraph 框架构建多智能体协同 RAG 知识库智能问答系统，依托 Agent Harness 理念调度优化检索链路，有效提升检索召回准确率，支撑企业级标准化话术问答落地；"));
  out.push(bullet("实现采购 Agent 模块完整业务闭环：基于 n8n 工作流编排完整业务流程，独立开发采购补货 Agent 模块，对接业务实时数据，联动 RAG 知识智能体生成精准补货策略，实现采购需求自动化分析落地；"));
  out.push(bullet("实现 n8n 引擎与后端的通信：对接飞书开放平台 Webhook 接口，实现消息自动化推送预警，并接收飞书多维表格实时数据更新业务、审核回调等业务闭环；"));
  out.push(bullet("向量库读写并发优化：引入 RabbitMQ 消息队列异步解耦文档向量化入库流程，结合 Redis-Stack 缓存优化向量库读写并发压力，实现请求削峰，增强向量数据库吞吐与系统抗冲击能力。"));

  return out;
}

// ---- 组装：左栏 + 右栏 用 Table 模拟 ----
const sideWidth = 3400;
const bodyWidth = 8506;

const sideCell = new TableCell({
  width: { size: sideWidth, type: WidthType.DXA },
  shading: { fill: c(S.bg), type: ShadingType.CLEAR },
  margins: { top: 400, bottom: 400, left: 300, right: 200 },
  verticalAlign: VerticalAlign.TOP,
  borders: { top: NB, bottom: NB, left: NB, right: NB },
  children: buildSidebar(),
});

const bodyCell = new TableCell({
  width: { size: bodyWidth, type: WidthType.DXA },
  margins: { top: 400, bottom: 400, left: 300, right: 300 },
  verticalAlign: VerticalAlign.TOP,
  borders: { top: NB, bottom: NB, left: NB, right: NB },
  children: buildBody(),
});

const layoutTable = new Table({
  columnWidths: [sideWidth, bodyWidth],
  borders: allNoBorders,
  rows: [new TableRow({
    cantSplit: false,
    height: { value: 16038, rule: HeightRule.EXACT },
    children: [sideCell, bodyCell],
  })],
});

const doc = new Document({
  styles: {
    default: {
      document: {
        run: { font: { ascii: "Microsoft YaHei", eastAsia: "Microsoft YaHei" }, size: 18, color: c(S.body) },
        paragraph: { spacing: { line: 276 } },
      },
    },
  },
  sections: [
    {
      properties: {
        page: {
          size: { width: 11906, height: 16838 },
          margin: { top: 0, bottom: 0, left: 0, right: 0, header: 0, footer: 0, gutter: 0 },
        },
      },
      children: [layoutTable],
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const out = "C:\\Users\\32584\\Desktop\\实验文件\\简历\\周建波_简历_AI_Agent.docx";
  fs.writeFileSync(out, buf);
  console.log("生成完成:", out, "size:", buf.length);
});
