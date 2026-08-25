export const roleOptions = [
  "管理员",
  "运营专员",
  "采购专员",
  "客服专员",
  "物流专员",
  "财务专员",
  "财务主管",
  "商家"
];

// 每个菜单项配置哪些角色可见
export const navItems = [
  { path: "/merchant", label: "商家工作台", hint: "经营管理", icon: "merchant", roles: ["管理员", "商家"] },
  { path: "/workflow", label: "商品上架", hint: "工单流转", icon: "workflow", roles: ["管理员", "商家", "采购专员", "运营专员"] },
  { path: "/dashboard", label: "首页看板", hint: "经营总览", icon: "dashboard", roles: ["管理员", "运营专员", "采购专员", "客服专员", "物流专员", "财务专员", "商家"] },
  { path: "/chat", label: "智能问答", hint: "AI助手", icon: "chat", roles: ["管理员", "运营专员", "采购专员", "客服专员", "物流专员", "财务专员", "商家", "客户"] },
  { path: "/tasks", label: "任务中心", hint: "统一流转", icon: "tasks", roles: ["管理员", "运营专员", "采购专员", "客服专员", "物流专员", "财务专员", "商家"] },
  { path: "/operations", label: "运营中台", hint: "选品与 Listing", icon: "operations", roles: ["管理员", "运营专员"] },
  { path: "/procurement", label: "采购业务", hint: "库存与工作流", icon: "procurement", roles: ["管理员", "采购专员", "财务主管"] },
  { path: "/logistics", label: "订单物流", hint: "履约与轨迹", icon: "logistics", roles: ["管理员", "物流专员"] },
  { path: "/finance", label: "财务结算", hint: "利润与对账", icon: "finance", roles: ["管理员", "财务专员", "财务主管"] },
  { path: "/service", label: "客服中心", hint: "工单与话术", icon: "service", roles: ["管理员", "客服专员"] },
  { path: "/knowledge", label: "知识库", hint: "文档管理", icon: "knowledge", roles: ["管理员", "运营专员", "客服专员", "物流专员", "财务专员"] },
  { path: "/approvals", label: "审核预警", hint: "审批与提醒", icon: "approvals", roles: ["管理员", "运营专员", "采购专员", "客服专员", "物流专员", "财务专员", "商家"] },
  { path: "/admin", label: "系统管理", hint: "配置与集成", icon: "admin", roles: ["管理员"] }
];

// ── 各角色任务数据 ──
export const roleTasks = {
  采购专员: [
    { taskNo: "PO-LOW-240702", type: "补货申请", source: "系统生成", module: "采购库存", owner: "采购专员", status: "处理中", priority: "P1", due: "07-04 12:00", desc: "积雪草舒缓爽肤水库存低于安全线，需补货1200件" },
    { taskNo: "PO-BAT-240705", type: "临期处理", source: "系统生成", module: "采购库存", owner: "采购专员", status: "待处理", priority: "P1", due: "07-06 18:00", desc: "维C亮白面膜批次BAT_001剩余35天到期，需发起清仓" },
    { taskNo: "PO-SUP-240708", type: "供应商比价", source: "手动创建", module: "采购库存", owner: "采购专员", status: "待处理", priority: "P2", due: "07-10 17:00", desc: "对比3家供应商对MASK-VITAMIN-C的报价" },
    { taskNo: "PO-ORD-240709", type: "订单跟进", source: "系统生成", module: "采购库存", owner: "采购专员", status: "处理中", priority: "P2", due: "07-12 12:00", desc: "PO_20260709_0001订单已审批，需跟进供应商发货" },
    { taskNo: "PO-COST-240710", type: "成本异常", source: "系统生成", module: "采购库存", owner: "采购专员", status: "待处理", priority: "P2", due: "07-13 18:00", desc: "TONER-CICA-150ML采购单价连续3月上涨，需评估替代方案" }
  ],
  运营专员: [
    { taskNo: "AI-OPS-240701", type: "Listing 优化", source: "手动创建", module: "运营中台", owner: "运营专员", status: "待审核", priority: "P1", due: "07-03 18:00", desc: "维C精华Listing重写，预计CTR提升8%-12%" },
    { taskNo: "AI-AD-240703", type: "广告调整", source: "系统生成", module: "运营中台", owner: "运营专员", status: "处理中", priority: "P1", due: "07-05 12:00", desc: "精华类目广告ROI下降至2.8，需调整竞价策略" },
    { taskNo: "AI-SEL-240706", type: "选品分析", source: "手动创建", module: "运营中台", owner: "运营专员", status: "待处理", priority: "P2", due: "07-08 17:00", desc: "分析Q3面膜类目趋势，筛选潜力新品" },
    { taskNo: "AI-PRO-240710", type: "促销方案", source: "系统生成", module: "运营中台", owner: "运营专员", status: "待审核", priority: "P2", due: "07-12 18:00", desc: "法国仓临期面膜促销方案待审批" }
  ],
  客服专员: [
    { taskNo: "CS-RMA-240704", type: "退款纠纷", source: "系统生成", module: "客服中心", owner: "客服专员", status: "待处理", priority: "P1", due: "07-03 20:00", desc: "Amazon US买家申请退款，原因：过敏反应" },
    { taskNo: "CS-TIC-240705", type: "工单处理", source: "系统生成", module: "客服中心", owner: "客服专员", status: "处理中", priority: "P1", due: "07-05 16:00", desc: "AliExpress FR买家反馈包裹破损" },
    { taskNo: "CS-FAQ-240708", type: "话术更新", source: "手动创建", module: "客服中心", owner: "客服专员", status: "待处理", priority: "P3", due: "07-10 18:00", desc: "更新敏感肤质客服回复SOP话术" }
  ],
  物流专员: [
    { taskNo: "LOG-EX-240703", type: "物流异常", source: "系统生成", module: "订单物流", owner: "物流专员", status: "高风险", priority: "P1", due: "07-03 16:30", desc: "YT2407039281德国清关延误，需联系货代" },
    { taskNo: "LOG-FAIL-240704", type: "妥投失败", source: "系统生成", module: "订单物流", owner: "物流专员", status: "待处理", priority: "P1", due: "07-04 14:00", desc: "LP2407031435美国末端妥投失败，需重派" },
    { taskNo: "LOG-OPT-240708", type: "渠道优化", source: "手动创建", module: "订单物流", owner: "物流专员", status: "待处理", priority: "P2", due: "07-10 18:00", desc: "评估法国专线替代方案，降低物流成本" }
  ],
  财务专员: [
    { taskNo: "FIN-REC-240702", type: "对账核算", source: "系统生成", module: "财务结算", owner: "财务专员", status: "待处理", priority: "P1", due: "07-05 18:00", desc: "6月亚马逊平台账单核对，差异金额$1,230" },
    { taskNo: "FIN-PNL-240705", type: "利润分析", source: "手动创建", module: "财务结算", owner: "财务专员", status: "处理中", priority: "P2", due: "07-08 17:00", desc: "Q2各SKU利润率分析，识别低利润产品" },
    { taskNo: "FIN-TAX-240708", type: "税务申报", source: "系统生成", module: "财务结算", owner: "财务专员", status: "待处理", priority: "P1", due: "07-15 18:00", desc: "7月德国VAT申报截止" }
  ],
  管理员: [
    { taskNo: "ADM-APV-240701", type: "审批决策", source: "系统生成", module: "系统管理", owner: "管理员", status: "待审批", priority: "P1", due: "07-03 18:00", desc: "法国仓临期面膜促销方案待审批" },
    { taskNo: "ADM-APV-240702", type: "预算审批", source: "系统生成", module: "系统管理", owner: "管理员", status: "待审批", priority: "P1", due: "07-04 12:00", desc: "VC精华预算追加申请" },
    { taskNo: "ADM-RISK-240705", type: "风险预警", source: "系统生成", module: "系统管理", owner: "管理员", status: "处理中", priority: "P1", due: "07-06 18:00", desc: "3个SKU库存健康度低于60%，需关注" },
    { taskNo: "ADM-SYS-240708", type: "系统维护", source: "手动创建", module: "系统管理", owner: "管理员", status: "待处理", priority: "P3", due: "07-12 18:00", desc: "更新知识库分类标签体系" }
  ],
  商家: [
    { taskNo: "SHOP-ORD-240701", type: "订单处理", source: "系统生成", module: "美妆商城", owner: "商家", status: "待处理", priority: "P1", due: "07-03 18:00", desc: "3个新订单待确认发货" },
    { taskNo: "SHOP-STK-240703", type: "库存预警", source: "系统生成", module: "美妆商城", owner: "商家", status: "待处理", priority: "P1", due: "07-05 12:00", desc: "积雪草爽肤水库存低于50件，需补货" },
    { taskNo: "SHOP-RVW-240705", type: "评价管理", source: "系统生成", module: "美妆商城", owner: "商家", status: "待处理", priority: "P2", due: "07-07 18:00", desc: "2条差评待回复处理" }
  ],
  客户: [
    { taskNo: "CUS-ORD-240701", type: "待收货", source: "系统生成", module: "美妆商城", owner: "客户", status: "处理中", priority: "P2", due: "07-08 18:00", desc: "订单ORD_20260701正在配送中，预计3天后到达" },
    { taskNo: "CUS-RVW-240703", type: "待评价", source: "系统生成", module: "美妆商城", owner: "客户", status: "待处理", priority: "P3", due: "07-15 18:00", desc: "您购买的维C亮白面膜已签收，欢迎评价" }
  ]
};

// 各角色首页数据
export const roleDashboardData = {
  采购专员: {
    metrics: [
      { label: "低库存SKU", value: "5", note: "低于安全库存线", tone: "red" },
      { label: "待处理建议", value: "4", note: "补货建议待审批", tone: "amber" },
      { label: "在途订单", value: "2", note: "预计3-7天到货", tone: "teal" },
      { label: "临期批次", value: "3", note: "90天内到期", tone: "amber" }
    ],
    alerts: [
      { title: "烟酰胺美白精华库存告急", level: "紧急", desc: "当前50件，安全库存500件，缺口450件" },
      { title: "积雪草爽肤水需紧急补货", level: "紧急", desc: "当前120件+在途50件，缺口330件" },
      { title: "维C面膜批次临期", level: "警告", desc: "BAT_001批次剩余35天到期，500件待处理" }
    ]
  },
  运营专员: {
    metrics: [
      { label: "在售Listing", value: "28", note: "本月新增3个", tone: "teal" },
      { label: "广告ROI", value: "3.7", note: "精华类目回升9%", tone: "teal" },
      { label: "待优化Listing", value: "5", note: "CTR低于行业均值", tone: "amber" },
      { label: "本月销售额", value: "$128K", note: "护肤类占比61%", tone: "teal" }
    ],
    alerts: [
      { title: "Listing优化待审核", level: "提醒", desc: "维C精华Listing重写方案待审核" },
      { title: "广告ROI异常", level: "警告", desc: "面膜类目广告ROI下降至2.8" }
    ]
  },
  客服专员: {
    metrics: [
      { label: "待处理工单", value: "8", note: "2个高优先级", tone: "red" },
      { label: "首响时效", value: "4m", note: "AI首轮覆盖68%", tone: "teal" },
      { label: "退款纠纷", value: "3", note: "1个过敏反馈", tone: "amber" },
      { label: "满意度", value: "94%", note: "较上月提升2%", tone: "teal" }
    ],
    alerts: [
      { title: "过敏反馈工单", level: "紧急", desc: "Amazon US买家反馈使用后过敏" },
      { title: "包裹破损投诉", level: "警告", desc: "AliExpress FR买家反馈包裹破损" }
    ]
  },
  物流专员: {
    metrics: [
      { label: "在途包裹", value: "156", note: "12个国际段", tone: "teal" },
      { label: "异常件", value: "4", note: "2个清关延误", tone: "red" },
      { label: "妥投率", value: "96%", note: "较上月提升1%", tone: "teal" },
      { label: "平均时效", value: "5.2天", note: "欧洲线偏慢", tone: "amber" }
    ],
    alerts: [
      { title: "德国清关延误", level: "紧急", desc: "YT2407039281清关延误3天" },
      { title: "美国妥投失败", level: "警告", desc: "LP2407031435末端妥投失败" }
    ]
  },
  财务专员: {
    metrics: [
      { label: "本月营收", value: "$128K", note: "环比增长7.8%", tone: "teal" },
      { label: "待对账", value: "3", note: "差异$1,230", tone: "amber" },
      { label: "净利润率", value: "21%", note: "较Q1提升3%", tone: "teal" },
      { label: "税务截止", value: "7天", note: "德国VAT申报", tone: "red" }
    ],
    alerts: [
      { title: "账单差异待核实", level: "警告", desc: "6月亚马逊平台账单差异$1,230" },
      { title: "德国VAT申报截止", level: "紧急", desc: "7月15日前需完成申报" }
    ]
  },
  管理员: {
    metrics: [
      { label: "本月销售额", value: "$128K", note: "护肤类占比61%", tone: "teal" },
      { label: "广告ROI", value: "3.7", note: "精华类目回升9%", tone: "teal" },
      { label: "库存健康度", value: "89%", note: "3个SKU临期预警", tone: "amber" },
      { label: "客服首响时效", value: "4m", note: "AI首轮覆盖68%", tone: "teal" }
    ],
    alerts: [
      { title: "多模块风险预警", level: "紧急", desc: "库存、物流、退款3个P1预警同时存在" },
      { title: "审批积压", level: "警告", desc: "2个P1审批待处理超过24小时" }
    ]
  },
  商家: {
    metrics: [
      { label: "今日订单", value: "12", note: "待发货3单", tone: "amber" },
      { label: "本月销售额", value: "¥38K", note: "环比增长15%", tone: "teal" },
      { label: "在售商品", value: "28", note: "5个库存预警", tone: "amber" },
      { label: "客户满意度", value: "4.8", note: "5分制", tone: "teal" }
    ],
    alerts: [
      { title: "新订单待处理", level: "紧急", desc: "3个订单超过2小时未发货" },
      { title: "库存预警", level: "警告", desc: "积雪草爽肤水库存低于安全线" }
    ]
  },
  客户: {
    metrics: [
      { label: "待收货", value: "2", note: "预计3天内到达", tone: "teal" },
      { label: "待评价", value: "1", note: "维C亮白面膜", tone: "amber" },
      { label: "积分余额", value: "580", note: "可兑换优惠券", tone: "teal" },
      { label: "优惠券", value: "3张", note: "1张即将过期", tone: "amber" }
    ],
    alerts: [
      { title: "订单配送中", level: "提醒", desc: "您的积雪草爽肤水正在配送中" },
      { title: "优惠券即将过期", level: "提醒", desc: "满200减30优惠券明天过期" }
    ]
  }
};

export const overviewCards = [
  { label: "本月销售额", value: "$128,430", note: "护肤类占比 61%" },
  { label: "广告 ROI", value: "3.7", note: "精华类目回升 9%" },
  { label: "库存健康度", value: "89%", note: "3 个 SKU 临期预警" },
  { label: "客服首响时效", value: "4m", note: "AI 首轮覆盖 68%" }
];

export const taskStats = [
  { label: "待审核任务", value: 12, tone: "amber" },
  { label: "处理中任务", value: 36, tone: "teal" },
  { label: "高风险事件", value: 6, tone: "red" },
  { label: "今日自动关闭", value: 18, tone: "slate" }
];

export const recentTasks = [
  {
    taskNo: "AI-OPS-240701",
    type: "Listing 优化",
    module: "运营中台",
    owner: "运营专员",
    status: "待审核",
    due: "07-03 18:00"
  },
  {
    taskNo: "PO-LOW-240702",
    type: "补货申请",
    module: "采购库存",
    owner: "采购专员",
    status: "处理中",
    due: "07-04 12:00"
  },
  {
    taskNo: "LOG-EX-240703",
    type: "物流异常",
    module: "订单物流",
    owner: "物流专员",
    status: "高风险",
    due: "07-03 16:30"
  },
  {
    taskNo: "CS-RMA-240704",
    type: "退款纠纷",
    module: "客服中心",
    owner: "客服专员",
    status: "待处理",
    due: "07-03 20:00"
  }
];

export const roleWorkspaces = {
  管理员: [
    ["经营看板", "关注销售、利润、库存周转、广告 ROI、退款率和整体审批效率。"],
    ["经营风险", "快速查看断货、利润异常、物流延误和大额退款。"],
    ["审批决策", "审批预算追加、补货计划、临期清仓和高风险售后方案。"]
  ],
  员工: [
    ["任务处理", "处理分配给您的各类业务任务。"],
    ["知识查询", "通过智能问答查询业务知识和操作规范。"],
    ["工单处理", "处理客户工单和异常事件。"]
  ]
};

export const businessLoop = [
  "趋势分析与选品",
  "采购补货与效期管理",
  "商品上架与广告投放",
  "订单履约与物流跟踪",
  "客服售后与纠纷处理",
  "财务复盘与知识沉淀"
];

export const operationPlans = [
  {
    sku: "VC-ESSENCE-30ML",
    topic: "维 C 精华 Listing 重写",
    result: "CTR 预估提升 8%-12%",
    action: "标题、五点、关键词包、A/B 测试"
  },
  {
    sku: "MASK-HYDRA-5PCS",
    topic: "面膜活动页脚本",
    result: "活动页上线中",
    action: "主图脚本、折扣词、FAQ 联动"
  }
];

export const procurementWarnings = [
  {
    sku: "TONER-CICA-150ML",
    warning: "可售天数 11 天",
    suggestion: "建议补货 1200 件",
    priority: "P1"
  },
  {
    sku: "MASK-HYDRA-5PCS",
    warning: "法国仓临期 120 天",
    suggestion: "发起促销清仓任务",
    priority: "P1"
  }
];

export const logisticsExceptions = [
  {
    trackingNo: "YT2407039281",
    country: "DE",
    reason: "清关延误",
    action: "转人工客服解释 + 渠道复核"
  },
  {
    trackingNo: "LP2407031435",
    country: "US",
    reason: "妥投失败",
    action: "重派末端 + 买家确认地址"
  }
];

export const financeStatements = [
  {
    period: "2026-06",
    sales: "$428,000",
    adCost: "$78,500",
    logistics: "$46,300",
    netProfit: "$91,200"
  },
  {
    period: "2026-05",
    sales: "$397,400",
    adCost: "$72,900",
    logistics: "$43,100",
    netProfit: "$84,600"
  }
];

export const serviceTickets = [
  {
    ticketNo: "CS-20260703-01",
    type: "过敏反馈",
    customer: "Amazon US Buyer",
    status: "处理中",
    owner: "客服专员"
  },
  {
    ticketNo: "CS-20260703-02",
    type: "包裹破损",
    customer: "AliExpress FR Buyer",
    status: "待处理",
    owner: "客服专员"
  }
];

export const knowledgeDocs = [
  {
    title: "Amazon 美妆类目标题规范",
    type: "平台规则",
    version: "v1.4",
    manager: "系统管理员"
  },
  {
    title: "敏感肤质客服回复 SOP",
    type: "客服话术",
    version: "v2.1",
    manager: "系统管理员"
  },
  {
    title: "海外仓临期清仓流程",
    type: "运营 SOP",
    version: "v1.2",
    manager: "系统管理员"
  }
];

export const approvalRecords = [
  {
    taskNo: "APP-240703-01",
    subject: "法国仓临期面膜促销方案",
    applicant: "运营专员",
    status: "待审批",
    level: "P1"
  },
  {
    taskNo: "APP-240703-02",
    subject: "VC 精华预算追加",
    applicant: "运营专员",
    status: "待审批",
    level: "P2"
  }
];

export const warningEvents = [
  {
    title: "低库存预警",
    level: "P1",
    owner: "采购专员",
    status: "处理中"
  },
  {
    title: "物流延误预警",
    level: "P1",
    owner: "物流专员",
    status: "待处理"
  },
  {
    title: "退款率偏高预警",
    level: "P2",
    owner: "客服专员",
    status: "待分析"
  }
];

export const adminModules = [
  {
    title: "权限管理",
    text: "用户、角色、菜单、数据权限、登录安全和审计日志。"
  },
  {
    title: "知识库管理",
    text: "规则文档、FAQ、SOP、合规资料上传、标签和版本维护。"
  },
  {
    title: "自动化管理",
    text: "流程模板、Webhook、同步任务、失败重试和通知策略。"
  },
  {
    title: "接口管理",
    text: "ERP、平台、广告、物流、飞书等接口配置和调用监控。"
  }
];

// ── 各角色智能问答页配置 ──
export const roleChatConfig = {
  采购专员: {
    title: "采购智能助手",
    subtitle: "基于采购知识库，为库存规则、补货规则、供应商规则和临期处理提供问答支持",
    welcome: "您好！我是采购智能助手，当前知识库模块主要回答采购规则、库存管理规则、供应商管理规则和临期处理SOP。涉及实时库存计算、生成补货单、供应商实时报价等操作，请进入采购工作流模块执行。",
    quickKeywords: [
      "采购补货规则是什么",
      "安全库存怎么计算",
      "库存低于多少需要预警",
      "临期批次如何处理",
      "供应商交期如何评估",
      "采购审批流程有哪些节点"
    ],
    actions: [
      { label: "补货规则说明", icon: "📘", type: "question", question: "请说明采购补货规则，包括安全库存、可售天数、在途库存和建议补货量的计算逻辑", desc: "解释补货计算口径" },
      { label: "库存预警规则", icon: "📊", type: "question", question: "库存预警规则有哪些？低库存、紧急补货和库存健康度分别如何判断", desc: "库存风险判断口径" },
      { label: "临期处理SOP", icon: "⚠️", type: "question", question: "临期批次应该如何分级预警和处理？请按采购、运营、仓库协同流程说明", desc: "效期风险处理规则" },
      { label: "供应商管理规则", icon: "🏭", type: "question", question: "供应商交期、报价、质量和履约能力应该如何评估？采购选择供应商时看哪些指标", desc: "供应商评估口径" }
    ]
  },
  运营专员: {
    title: "运营智能助手",
    subtitle: "基于知识库 + 实时销售/广告数据，为运营决策提供智能支持",
    welcome: "您好！我是运营智能助手，可以帮您优化Listing、分析广告、制定促销策略等。",
    quickKeywords: [
      "Listing优化建议",
      "广告ROI分析",
      "美妆类目趋势",
      "竞品分析方法",
      "促销活动策划",
      "关键词优化策略"
    ],
    actions: [
      { label: "Listing诊断", icon: "📝", type: "question", question: "帮我诊断当前在售Listing的标题、五点描述、关键词是否符合平台规范", desc: "检查Listing质量" },
      { label: "广告效果分析", icon: "📊", type: "question", question: "分析当前广告投放的ROI、ACOS和转化率，给出优化建议", desc: "广告投放效果" },
      { label: "选品趋势分析", icon: "🔍", type: "question", question: "分析Q3美妆类目的热门趋势和潜力新品", desc: "市场趋势洞察" }
    ]
  },
  客服专员: {
    title: "客服智能助手",
    subtitle: "基于知识库 + 实时工单数据，提升客服响应效率",
    welcome: "您好！我是客服智能助手，可以帮您查询话术、处理工单、分析客户反馈等。",
    quickKeywords: [
      "敏感肤质回复话术",
      "退款处理流程",
      "过敏投诉处理",
      "物流查询话术",
      "退换货政策",
      "客户满意度分析"
    ],
    actions: [
      { label: "查询客服话术", icon: "💬", type: "question", question: "搜索当前场景的客服回复话术和SOP", desc: "快速查找标准话术" },
      { label: "工单处理建议", icon: "📝", type: "question", question: "当前有哪些待处理工单，给出处理建议", desc: "工单智能建议" },
      { label: "FAQ知识库", icon: "📚", type: "question", question: "搜索客服FAQ中与当前问题相关的回答", desc: "常见问题查询" }
    ]
  },
  物流专员: {
    title: "物流智能助手",
    subtitle: "基于知识库 + 实时物流数据，提升履约效率",
    welcome: "您好！我是物流智能助手，可以帮您处理异常、优化渠道、跟踪包裹等。",
    quickKeywords: [
      "物流异常处理",
      "清关延误怎么办",
      "渠道时效对比",
      "海外仓规则",
      "妥投失败处理",
      "物流成本优化"
    ],
    actions: [
      { label: "异常包裹处理", icon: "🚨", type: "question", question: "当前有哪些物流异常包裹，给出处理建议", desc: "异常件智能处理" },
      { label: "渠道时效分析", icon: "📊", type: "question", question: "对比各物流渠道的时效和成本，推荐最优方案", desc: "渠道优化建议" },
      { label: "查询物流规则", icon: "📚", type: "question", question: "搜索物流配送、清关、海外仓相关的规则文档", desc: "物流规则查询" }
    ]
  },
  财务专员: {
    title: "财务智能助手",
    subtitle: "基于知识库 + 实时财务数据，提升财务分析效率",
    welcome: "您好！我是财务智能助手，可以帮您对账、分析利润、查询税务规则等。",
    quickKeywords: [
      "对账差异分析",
      "利润率计算",
      "VAT申报规则",
      "成本结构分析",
      "汇率影响评估",
      "平台费用明细"
    ],
    actions: [
      { label: "对账异常检查", icon: "🔍", type: "question", question: "检查当前账期的对账差异，给出核实建议", desc: "账单差异分析" },
      { label: "利润分析", icon: "💰", type: "question", question: "分析各SKU的利润率，识别低利润和亏损产品", desc: "利润率洞察" },
      { label: "税务规则查询", icon: "📚", type: "question", question: "搜索各国VAT、关税、税务申报相关的规则文档", desc: "税务合规查询" }
    ]
  },
  管理员: {
    title: "智能问答中心",
    subtitle: "基于企业知识库 + 全域业务数据，为管理决策提供智能支持",
    welcome: "您好！我是全域业务智能助手，可以查询各部门知识库、监控系统状态、辅助审批决策等。",
    quickKeywords: [
      "系统运行状态",
      "各部门任务概览",
      "风险预警汇总",
      "审批流程查询",
      "知识库使用统计",
      "业务指标总览"
    ],
    actions: [
      { label: "系统状态总览", icon: "📊", type: "question", question: "汇总当前系统各模块的运行状态和风险预警", desc: "全局状态监控" },
      { label: "知识库同步", icon: "🔄", type: "question", question: "当前知识库有多少文档，最近的同步状态如何", desc: "知识库管理" },
      { label: "跨部门风险", icon: "⚠️", type: "question", question: "汇总当前所有P1/P2级别的风险预警和待处理事项", desc: "风险全景视图" }
    ]
  },
  商家: {
    title: "商家助手",
    subtitle: "基于知识库 + 实时店铺数据，为店铺经营提供智能支持",
    welcome: "您好！我是商家助手，可以帮您管理店铺、分析销售、处理订单、优化商品等。",
    quickKeywords: [
      "今日销售情况",
      "哪些商品卖得好",
      "库存预警商品",
      "客户评价分析",
      "促销活动建议",
      "店铺运营优化"
    ],
    actions: [
      { label: "店铺经营分析", icon: "📊", type: "question", question: "分析本周店铺销售数据，包括销量、客单价、转化率", desc: "销售数据洞察" },
      { label: "商品优化建议", icon: "🏷️", type: "question", question: "分析在售商品的标题、描述、图片质量，给出优化建议", desc: "Listing质量诊断" },
      { label: "进入商城", icon: "🛒", type: "navigate", target: "/store", desc: "查看商城前台" }
    ]
  },
  客户: {
    title: "购物助手",
    subtitle: "智能推荐商品、解答购物疑问、协助售后服务",
    welcome: "您好！我是您的购物助手，可以帮您推荐商品、查询订单、解答美妆护肤问题等。有什么可以帮您的吗？",
    quickKeywords: [
      "推荐适合我的护肤品",
      "我的订单到哪了",
      "如何申请退货",
      "敏感肌肤用什么好",
      "有没有优惠活动",
      "积分怎么兑换"
    ],
    actions: [
      { label: "智能推荐", icon: "✨", type: "question", question: "根据我的购买记录，推荐适合我的美妆护肤产品", desc: "个性化商品推荐" },
      { label: "查询订单", icon: "📦", type: "question", question: "查询我最近的订单物流状态", desc: "订单物流跟踪" },
      { label: "进入商城", icon: "🛒", type: "navigate", target: "/store", desc: "浏览商品购物" }
    ]
  }
};

// ═══ 商品上架工单流转数据 ═══
// 状态流转：商家提交→待采购拍照→待运营编写→待商家审核→待上架→已上架
export const productApplications = [
  {
    id: "APP-20260701-001",
    product_name: "玫瑰精油面膜 10片装",
    category: "面膜",
    status: "待采购拍照",
    description: "新品牌玫瑰精油面膜，主打保湿修护，10片独立包装",
    specifications: "规格：25ml/片，10片/盒；保质期：24个月",
    target_price: 68,
    suggested_retail: 99,
    submitted_by: "商家A",
    submitted_at: "2026-07-01 10:30",
    real_photos: [],
    detail_content: "",
    materials: [],
    merchant_feedback: "",
    approval_note: "",
    timeline: [
      { step: "商家提交申请", time: "07-01 10:30", operator: "商家A" }
    ]
  },
  {
    id: "APP-20260702-002",
    product_name: "视黄醇夜间精华 30ml",
    category: "精华液",
    status: "待运营编写",
    description: "0.5%视黄醇浓度，适合初老肌肤，夜间修护配方",
    specifications: "规格：30ml/瓶；保质期：36个月",
    target_price: 128,
    suggested_retail: 188,
    submitted_by: "商家A",
    submitted_at: "2026-07-02 14:20",
    real_photos: ["实图1-正面.jpg", "实图2-背面.jpg", "实图3-质地.jpg"],
    detail_content: "",
    materials: [],
    merchant_feedback: "",
    approval_note: "",
    timeline: [
      { step: "商家提交申请", time: "07-02 14:20", operator: "商家A" },
      { step: "采购完成拍照", time: "07-04 09:15", operator: "采购部-李明" }
    ]
  },
  {
    id: "APP-20260703-003",
    product_name: "玻尿酸保湿面霜 50g",
    category: "护肤品",
    status: "待商家审核",
    description: "三重玻尿酸配方，深层补水锁水，适合干性肌肤",
    specifications: "规格：50g/罐；保质期：24个月",
    target_price: 89,
    suggested_retail: 138,
    submitted_by: "商家A",
    submitted_at: "2026-07-03 11:00",
    real_photos: ["正面.jpg", "侧面.jpg", "质地展示.jpg", "成分表.jpg"],
    detail_content: "三重玻尿酸配方，蕴含小分子、中分子、大分子玻尿酸，层层渗透肌肤，24小时持久保湿。特别适合干性及敏感肌肤使用，质地轻薄不油腻，吸收快速。",
    materials: ["主图5张", "详情长图1张", "卖点文案1套"],
    merchant_feedback: "",
    approval_note: "",
    timeline: [
      { step: "商家提交申请", time: "07-03 11:00", operator: "商家A" },
      { step: "采购完成拍照", time: "07-04 16:30", operator: "采购部-李明" },
      { step: "运营提交素材", time: "07-06 10:45", operator: "运营部-王芳" }
    ]
  },
  {
    id: "APP-20260705-004",
    product_name: "绿茶控油洁面乳 120ml",
    category: "洁面",
    status: "已上架",
    description: "绿茶提取物配方，温和清洁不紧绷，控油效果显著",
    specifications: "规格：120ml/支；保质期：36个月",
    target_price: 45,
    suggested_retail: 69,
    submitted_by: "商家A",
    submitted_at: "2026-07-05 09:00",
    real_photos: ["正面.jpg", "背面.jpg", "泡沫展示.jpg"],
    detail_content: "绿茶精华洁面乳，采用氨基酸表活配方，泡沫细腔温和不刺激。富含绿茶多酚，有效控油同时保持肌肤水分平衡。",
    materials: ["主图5张", "详情长图1张", "卖点文案1套", "视频素材1条"],
    merchant_feedback: "素材很好，同意上架",
    approval_note: "审核通过，已上架",
    timeline: [
      { step: "商家提交申请", time: "07-05 09:00", operator: "商家A" },
      { step: "采购完成拍照", time: "07-06 11:20", operator: "采购部-李明" },
      { step: "运营提交素材", time: "07-07 15:00", operator: "运营部-王芳" },
      { step: "商家审核通过", time: "07-08 09:30", operator: "商家A" },
      { step: "已批准上架", time: "07-08 14:00", operator: "运营部-王芳" }
    ]
  }
];
