// 简历生成脚本 —— 单栏布局，铺满一页（内容充实，控制在一页内）
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, AlignmentType, VerticalAlign,
  HeightRule, TabStopType,
} = require("docx");
const fs = require("fs");

const C = {
  dark: "1A2636",
  accent: "2980B9",
  title: "1A2636",
  body: "2C3E50",
  sec: "6B8599",
};
const c = (hex) => hex.replace("#", "");
const NB = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const allNoBorders = { top: NB, bottom: NB, left: NB, right: NB, insideHorizontal: NB, insideVertical: NB };

function headerBanner() {
  return [
    // 姓名（居中大字）
    new Paragraph({
      spacing: { before: 120, after: 30, line: 240 },
      alignment: AlignmentType.CENTER,
      children: [
        new TextRun({ text: "周建波", size: 44, bold: true, color: c(C.title), font: "SimHei" }),
      ],
    }),
    // 职位（居中 accent 色，带左右分隔线效果用文字模拟）
    new Paragraph({
      spacing: { before: 0, after: 60, line: 240 },
      alignment: AlignmentType.CENTER,
      border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: c(C.accent), space: 8 } },
      children: [
        new TextRun({ text: "AI Agent 开发工程师", size: 22, color: c(C.accent), bold: true, font: "Microsoft YaHei" }),
      ],
    }),
    // 联系方式（居中，三段用 | 分隔）
    new Paragraph({
      spacing: { before: 30, after: 60, line: 240 },
      alignment: AlignmentType.CENTER,
      children: [
        new TextRun({ text: "18978701373", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
        new TextRun({ text: "  |  ", size: 17, color: c(C.accent), font: "Microsoft YaHei" }),
        new TextRun({ text: "3258474135@qq.com", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
        new TextRun({ text: "  |  ", size: 17, color: c(C.accent), font: "Microsoft YaHei" }),
        new TextRun({ text: "本科", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
      ],
    }),
  ];
}

function sectionHeading(zh, en) {
  return new Paragraph({
    spacing: { before: 140, after: 40, line: 240 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 5, color: c(C.accent), space: 2 } },
    children: [
      new TextRun({ text: zh, size: 21, bold: true, color: c(C.accent), font: "SimHei" }),
      new TextRun({ text: "  " + en, size: 16, color: c(C.sec), italics: true, font: "Times New Roman" }),
    ],
  });
}

function entryHeader(left, mid, right) {
  return new Paragraph({
    spacing: { before: 80, after: 20, line: 240 },
    tabStops: [{ type: TabStopType.RIGHT, position: 10506 }],
    children: [
      new TextRun({ text: left, size: 20, bold: true, color: c(C.title), font: "Microsoft YaHei" }),
      new TextRun({ text: "    " + (mid || ""), size: 18, color: c(C.accent), font: "Microsoft YaHei" }),
      new TextRun({ text: "\t" + (right || ""), size: 17, color: c(C.sec), font: "Microsoft YaHei" }),
    ],
  });
}

function metaLine(label, text) {
  return new Paragraph({
    spacing: { before: 15, after: 15, line: 240 },
    children: [
      new TextRun({ text: label, size: 17, bold: true, color: c(C.sec), font: "Microsoft YaHei" }),
      new TextRun({ text, size: 17, color: c(C.body), font: "Microsoft YaHei" }),
    ],
  });
}

// bullet 支持 parts：[{text, bold?}] 数组，实现重点加粗
function bullet(parts) {
  const runs = [new TextRun({ text: "\u2022 ", size: 17, color: c(C.accent), font: "Microsoft YaHei" })];
  if (typeof parts === "string") {
    runs.push(new TextRun({ text: parts, size: 17, color: c(C.body), font: "Microsoft YaHei" }));
  } else {
    for (const p of parts) {
      runs.push(new TextRun({ text: p.text, size: 17, bold: !!p.bold, color: p.bold ? c(C.title) : c(C.body), font: "Microsoft YaHei" }));
    }
  }
  return new Paragraph({
    spacing: { before: 15, after: 15, line: 240 },
    indent: { left: 200, hanging: 200 },
    children: runs,
  });
}

const children = [
  ...headerBanner(),

  // 教育背景
  sectionHeading("教育背景", "Education"),
  new Paragraph({
    spacing: { before: 40, after: 15, line: 240 },
    tabStops: [{ type: TabStopType.RIGHT, position: 10506 }],
    children: [
      new TextRun({ text: "桂林电子科技大学", size: 19, bold: true, color: c(C.title), font: "Microsoft YaHei" }),
      new TextRun({ text: "  信息管理与信息系统 / 本科", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
      new TextRun({ text: "\t2022.09 - 2026.06", size: 16, color: c(C.sec), font: "Microsoft YaHei" }),
    ],
  }),
  new Paragraph({
    spacing: { before: 10, after: 5, line: 240 },
    children: [
      new TextRun({ text: "学习成绩：年级前 30%    主修课程：Java 程序设计、Java EE 开发、Web 前端开发、计算机网络、数据库系统原理、操作系统原理等", size: 16, color: c(C.sec), font: "Microsoft YaHei" }),
    ],
  }),

  // 工作经历
  sectionHeading("工作经历", "Work Experience"),
  entryHeader("跨境电商 AI Agent 工作台", "AI Agent 开发", "2025.06 - 至今"),
  metaLine("技术栈：", "LangGraph + MCP + FastAPI + Python + Vue3/TypeScript + ChromaDB + 飞书开放平台 + n8n"),
  metaLine("项目描述：", "面向跨境电商的 AI Agent 系统，覆盖客服咨询、订单查询、售后审批、风控复核、跨境数据同步对账全链路，对话驱动业务，打通飞书机器人与 n8n 工作流，实现运营数据自动对账与异常告警推送。"),
  bullet([
    { text: "主导同步 Agent 设计与开发：", bold: true },
    { text: "独立负责 SyncAgent 三类能力（触发采集 / 数据查询 / 异常解释），3 级 action 推断支持多轮承接；触发型用 HumanInLoop + n8n 异步采集 " },
    { text: "4 平台（Amazon/TikTok/GoogleAds/ERP）", bold: true },
    { text: " 数据，回调后跑对账引擎（订单vs支付+广告ROAS）按天幂等落库 SQLite，修复 " },
    { text: "5 个闭环断裂点", bold: true },
    { text: "，结果按原通道主动推送飞书；上线后对账覆盖率从 0 提升至 " },
    { text: "100%", bold: true },
    { text: "，异常发现时效从次日人工缩短至 " },
    { text: "30 秒内自动告警", bold: true },
    { text: "，用户无需轮询即可收到结果。" },
  ]),
  bullet([
    { text: "参与多 Agent 协作编排：", bold: true },
    { text: "基于 LangGraph 状态图编排路由 + " },
    { text: "5 个业务 Agent", bold: true },
    { text: "，MCP 调度中心管理 " },
    { text: "4 个 stdio 子进程工具", bold: true },
    { text: "（熔断+LRU+ACL），协助优化 LLM 意图识别与护栏，核心对账意图召回率稳定在 " },
    { text: "95% 以上", bold: true },
    { text: "。" },
  ]),
  bullet([
    { text: "支持 RAG 与飞书集成联调：", bold: true },
    { text: "配合实现向量+BM25+rerank 的 7 步 RAG 链路（检索 " },
    { text: "Top8→rerank Top3", bold: true },
    { text: "），对接飞书（wss 长连接/审批回流/异步推送），解决跨事件循环投递等工程难题，保障同步 Agent 结果推送链路畅通。" },
  ]),

  // 项目经历
  sectionHeading("项目经历", "Projects"),
  entryHeader("多智能体采购补货 Agent 系统", "AI Agent 开发", "2025.03 - 2025.6"),
  metaLine("技术栈：", "Python + LangGraph + LangChain + n8n + RAG + 飞书开放平台 + RabbitMQ + Redis-Stack + 向量数据库"),
  metaLine("项目描述：", "基于 Python 与 LangGraph+LangChain 搭建多智能体架构，拆分独立业务 Agent 实现解耦与协同；通过 n8n 编排业务流程，结合 RAG 与大模型实现飞书表格数据实时获取、AI 分析、人工审核到通知的全链路自动化。"),
  bullet([
    { text: "知识库智能问答搭建：", bold: true },
    { text: "基于 LangGraph 构建多智能体协同 RAG 问答系统，依托 Agent Harness 调度优化检索链路，召回准确率提升约 " },
    { text: "30%", bold: true },
    { text: "，支撑企业级标准化话术问答落地。" },
  ]),
  bullet([
    { text: "采购 Agent 业务闭环：", bold: true },
    { text: "独立开发采购补货 Agent 模块，n8n 编排完整流程，对接实时数据联动 RAG 生成补货策略，实现采购需求 " },
    { text: "从人工分析到自动化的全闭环", bold: true },
    { text: "。" },
  ]),
  bullet([
    { text: "n8n 后端通信：", bold: true },
    { text: "对接飞书 Webhook，实现消息推送预警与多维表格实时数据更新、审核回调闭环，日均处理 " },
    { text: "100+ 条审批事件", bold: true },
    { text: "。" },
  ]),
  bullet([
    { text: "向量库并发优化：", bold: true },
    { text: "引入 RabbitMQ 异步解耦文档向量化入库，结合 Redis-Stack 缓存优化读写并发，向量库吞吐提升 " },
    { text: "3 倍以上", bold: true },
    { text: "，有效应对高峰期请求削峰。" },
  ]),

  // 专业技能（两段式：编程与工程能力 + Agent 开发能力）
  sectionHeading("专业技能", "Skills"),
  new Paragraph({
    spacing: { before: 60, after: 20, line: 240 },
    children: [
      new TextRun({ text: "编程与工程能力", size: 18, bold: true, color: c(C.title), font: "Microsoft YaHei" }),
    ],
  }),
  new Paragraph({
    spacing: { before: 10, after: 20, line: 240 },
    indent: { left: 200 },
    children: [
      new TextRun({ text: "熟练使用 Java、Python 等编程语言，具备良好的代码编写与工程化能力；熟悉 Spring、Spring Boot、MyBatis 等后端开发技能；熟悉 MySQL 和 SQL 编写，具备一定的数据建模能力；熟悉 Git、Maven 等工具；熟悉 Linux 常用命令、日志分析及问题排查；熟悉 Vibe Coding 工具的使用，善于结合 Codex、Claude 等大模型工具进行项目分析、问题研究与代码开发，能够利用 AI 提升研发效率；了解 LSTM、Transformer 等模型。", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
    ],
  }),
  new Paragraph({
    spacing: { before: 30, after: 20, line: 240 },
    children: [
      new TextRun({ text: "Agent 开发能力", size: 18, bold: true, color: c(C.title), font: "Microsoft YaHei" }),
    ],
  }),
  new Paragraph({
    spacing: { before: 10, after: 20, line: 240 },
    indent: { left: 200 },
    children: [
      new TextRun({ text: "熟悉 LangGraph、LangChain 等 Agent 开发框架，具备基于 StateGraph 构建 Agent Workflow 的实践经验；熟悉 Prompt Engineering、Tool Calling、Function Calling、Structured Output 等能力；了解 Memory、RAG、MCP、多 Agent 协作等常见架构设计；具备基于 OpenAI/Gemini/DeepSeek 等大模型 API 的开发经验。", size: 17, color: c(C.body), font: "Microsoft YaHei" }),
    ],
  }),

  // 技能证书
  sectionHeading("技能证书", "Certifications"),
  new Paragraph({
    spacing: { before: 50, after: 20, line: 264 },
    children: [
      new TextRun({ text: "\u2022 2025 年  第十六届蓝桥杯大赛 Java 软件省二", size: 18, color: c(C.body), font: "Microsoft YaHei" }),
      new TextRun({ text: "        \u2022 2025 年  计算机三级", size: 18, color: c(C.body), font: "Microsoft YaHei" }),
    ],
  }),
];

const doc = new Document({
  styles: {
    default: {
      document: {
        run: { font: { ascii: "Microsoft YaHei", eastAsia: "Microsoft YaHei" }, size: 17, color: c(C.body) },
        paragraph: { spacing: { line: 240 } },
      },
    },
  },
  sections: [
    {
      properties: {
        page: {
          size: { width: 11906, height: 16838 },
          margin: { top: 0, bottom: 400, left: 700, right: 700, header: 0, footer: 0, gutter: 0 },
        },
      },
      children: children,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const out = "C:\\Users\\32584\\Desktop\\实验文件\\简历\\周建波_简历_AI_Agent.docx";
  fs.writeFileSync(out, buf);
  console.log("生成完成:", out, "size:", buf.length);
});
