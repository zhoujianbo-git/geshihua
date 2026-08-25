<script setup>
import { ref, computed } from "vue";
import SectionBlock from "../components/SectionBlock.vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("users");
const tabs = [
  { key: "users", label: "用户管理", icon: "users" },
  { key: "roles", label: "角色权限", icon: "shield" },
  { key: "logs", label: "日志监控", icon: "activity" },
  { key: "model", label: "模型用量", icon: "barChart" },
  { key: "dict", label: "字典管理", icon: "list" },
  { key: "auto", label: "自动化配置", icon: "zap" },
  { key: "integration", label: "集成接口", icon: "externalLink" }
];

// ── 用户管理 ──
const users = ref([
  { id: 1, name: "陈总", role: "管理层", department: "总经理办公室", email: "chen@company.com", status: "启用", lastLogin: "2026-07-11 09:02" },
  { id: 2, name: "林经理", role: "业务负责人", department: "业务部", email: "lin@company.com", status: "启用", lastLogin: "2026-07-11 08:45" },
  { id: 3, name: "张运营", role: "运营专员", department: "运营部", email: "zhang@company.com", status: "启用", lastLogin: "2026-07-10 18:30" },
  { id: 4, name: "李采购", role: "采购专员", department: "采购部", email: "li@company.com", status: "启用", lastLogin: "2026-07-10 17:15" },
  { id: 5, name: "王物流", role: "物流专员", department: "仓储物流部", email: "wang@company.com", status: "启用", lastLogin: "2026-07-10 16:20" },
  { id: 6, name: "赵财务", role: "财务专员", department: "财务部", email: "zhao@company.com", status: "启用", lastLogin: "2026-07-10 15:00" },
  { id: 7, name: "刘客服", role: "客服专员", department: "客服部", email: "liu@company.com", status: "启用", lastLogin: "2026-07-11 08:55" },
  { id: 8, name: "周管理", role: "系统管理员", department: "IT部", email: "zhou@company.com", status: "启用", lastLogin: "2026-07-11 09:10" },
  { id: 9, name: "吴运营", role: "运营专员", department: "运营部", email: "wu@company.com", status: "禁用", lastLogin: "2026-06-28 10:00" },
  { id: 10, name: "郑商家", role: "商家", department: "外部合作方", email: "zheng@brand.com", status: "启用", lastLogin: "2026-07-09 14:30" }
]);
const userSearch = ref("");
const filteredUsers = computed(() => {
  if (!userSearch.value) return users.value;
  const kw = userSearch.value.toLowerCase();
  return users.value.filter(u => u.name.includes(kw) || u.role.includes(kw) || u.department.includes(kw));
});

// ── 角色权限 ──
const roles = [
  { name: "管理层", users: 1, perms: ["全局看板", "财务报表", "审批中心", "全部模块只读"], desc: "查看全局数据，审批高级别申请" },
  { name: "业务负责人", users: 1, perms: ["审批中心", "业务看板", "任务分配", "运营/采购/物流/财务只读"], desc: "审批业务申请，管理跨部门协作" },
  { name: "运营专员", users: 2, perms: ["运营中台", "Listing管理", "广告管理", "选品分析", "知识库-运营SOP"], desc: "选品、Listing、广告投放、活动管理" },
  { name: "采购专员", users: 1, perms: ["采购库存中心", "供应商管理", "采购订单", "知识库-采购规则"], desc: "采购补货、供应商管理、库存监控" },
  { name: "物流专员", users: 1, perms: ["订单物流中心", "渠道路由", "异常工单", "知识库-物流规则"], desc: "物流调度、轨迹跟踪、异常处理" },
  { name: "财务专员", users: 1, perms: ["财务结算中心", "对账管理", "利润分析", "知识库-财务规则"], desc: "对账、利润分析、费用归因" },
  { name: "客服专员", users: 1, perms: ["客服服务中心", "工单管理", "话术库", "知识库-客服FAQ"], desc: "客户咨询、工单处理、差评跟进" },
  { name: "系统管理员", users: 1, perms: ["系统管理中心", "用户管理", "角色权限", "日志监控", "字典管理", "自动化配置", "知识库管理"], desc: "平台配置、权限管理、系统维护" },
  { name: "商家", users: 1, perms: ["商家后台", "商品审核", "库存查看", "订单查看"], desc: "商品审核、库存查看、订单跟踪" }
];

// ── 日志监控 ──
const logFilter = ref("all");
const logs = [
  { time: "2026-07-11 09:12:33", user: "周管理", type: "系统", action: "修改用户权限", detail: "将张运营的角色从只读改为编辑", level: "INFO" },
  { time: "2026-07-11 09:05:18", user: "系统", type: "自动化", action: "库存同步完成", detail: "同步 128 个 SKU 库存数据，耗时 3.2s", level: "INFO" },
  { time: "2026-07-11 08:58:42", user: "李采购", type: "业务", action: "创建补货申请", detail: "SKU-00123 补货 500 件，供应商：广州美妆", level: "INFO" },
  { time: "2026-07-11 08:45:10", user: "系统", type: "告警", action: "库存预警触发", detail: "SKU-00456 可售天数低于 7 天阈值", level: "WARN" },
  { time: "2026-07-11 08:30:05", user: "系统", type: "自动化", action: "广告数据同步", detail: "同步 Amazon 广告数据，发现 2 条异常", level: "WARN" },
  { time: "2026-07-11 08:15:00", user: "系统", type: "自动化", action: "物流轨迹更新", detail: "更新 45 个包裹轨迹，1 个清关延误", level: "WARN" },
  { time: "2026-07-10 23:00:00", user: "系统", type: "自动化", action: "日报生成", detail: "自动生成 7 月 10 日运营日报", level: "INFO" },
  { time: "2026-07-10 22:30:15", user: "系统", type: "错误", action: "API 调用失败", detail: "Amazon Seller API 超时 (HTTP 504)，自动重试成功", level: "ERROR" },
  { time: "2026-07-10 18:45:22", user: "林经理", type: "业务", action: "审批通过", detail: "通过李采购的补货申请 PO-20260710-003", level: "INFO" },
  { time: "2026-07-10 17:20:33", user: "系统", type: "告警", action: "广告 ACOS 超标", detail: "广告组 SP-面膜套装 ACOS 达到 46.2%，超过 40% 阈值", level: "WARN" }
];
const logTypes = ["all", "系统", "业务", "自动化", "告警", "错误"];
const filteredLogs = computed(() => {
  if (logFilter.value === "all") return logs;
  return logs.filter(l => l.type === logFilter.value);
});
function getLogColor(level) {
  return { INFO: "#2563eb", WARN: "#d9a86c", ERROR: "#c45757" }[level] || "#666";
}

// ── 字典管理 ──
const dictGroups = [
  { name: "商品分类", count: 12, items: ["护肤精华", "面膜", "防晒", "洁面", "爽肤水", "面霜", "眼霜", "身体乳", "唇部护理", "卸妆", "去角质", "套装"] },
  { name: "国家站点", count: 6, items: ["美国站", "欧洲站", "日本站", "东南亚站", "韩国站", "中东站"] },
  { name: "物流渠道", count: 8, items: ["DHL", "FedEx", "UPS", "云途", "燕文", "4PX", "FBA", "海外仓"] },
  { name: "币种", count: 5, items: ["USD", "EUR", "JPY", "GBP", "CNY"] },
  { name: "广告类型", count: 4, items: ["SP (商品推广)", "SB (品牌推广)", "SD (展示推广)", "SBV (视频推广)"] },
  { name: "审批状态", count: 5, items: ["待审批", "已通过", "已拒绝", "已撤回", "超时关闭"] },
  { name: "工单优先级", count: 4, items: ["紧急", "高", "中", "低"] },
  { name: "库存状态", count: 5, items: ["充足", "正常", "偏低", "预警", "断货"] }
];
const expandedDict = ref("");

// ── 自动化配置 ──
const autoRules = [
  { name: "库存预警自动补货", trigger: "可售天数 < 7天", action: "自动生成补货任务 + 通知采购", schedule: "每日 08:00", status: "启用", lastRun: "2026-07-11 08:00", success: 156, fail: 2 },
  { name: "广告 ACOS 超标告警", trigger: "ACOS > 40% 连续 3 天", action: "生成优化建议 + 通知运营", schedule: "每日 09:00", status: "启用", lastRun: "2026-07-11 09:00", success: 89, fail: 0 },
  { name: "物流异常自动分派", trigger: "揽收超 48h / 清关延误", action: "创建异常工单 + 通知物流专员", schedule: "每 4 小时", status: "启用", lastRun: "2026-07-11 08:15", success: 234, fail: 5 },
  { name: "差评预警通知", trigger: "评分 ≤ 3星 或 含负面关键词", action: "通知客服 + 生成跟进任务", schedule: "实时 (Webhook)", status: "启用", lastRun: "2026-07-10 22:10", success: 45, fail: 1 },
  { name: "日报自动生成", trigger: "定时触发", action: "汇总当日数据 → 生成日报 → 推送飞书", schedule: "每日 23:00", status: "启用", lastRun: "2026-07-10 23:00", success: 30, fail: 0 },
  { name: "库存数据同步", trigger: "定时触发", action: "从 ERP 同步库存 → 更新本地数据", schedule: "每 10 分钟", status: "启用", lastRun: "2026-07-11 09:10", success: 1440, fail: 12 },
  { name: "广告数据同步", trigger: "定时触发", action: "从 Amazon API 拉取广告数据", schedule: "每 30 分钟", status: "启用", lastRun: "2026-07-11 09:00", success: 720, fail: 8 },
  { name: "权限过期自动回收", trigger: "临时权限到期", action: "自动移除审批通过的临时权限", schedule: "每小时", status: "启用", lastRun: "2026-07-11 09:00", success: 18, fail: 0 }
];

// ── 集成接口 ──
const integrations = [
  { system: "Amazon Seller Central API", status: "已连接", protocol: "REST API", schedule: "每 30 分钟", data: "订单、广告、库存", health: 99.2, lastSync: "2026-07-11 09:00" },
  { system: "ERP 系统", status: "已连接", protocol: "REST API", schedule: "每 10 分钟", data: "采购、库存、入库", health: 98.8, lastSync: "2026-07-11 09:10" },
  { system: "物流服务商 (云途)", status: "已连接", protocol: "Webhook + REST", schedule: "实时 + 每 4h 校验", data: "轨迹、签收、异常", health: 97.5, lastSync: "2026-07-11 08:15" },
  { system: "飞书机器人", status: "已连接", protocol: "Webhook", schedule: "事件触发", data: "消息通知、日报推送", health: 99.9, lastSync: "2026-07-11 09:05" },
  { system: "知识库向量服务", status: "已连接", protocol: "gRPC", schedule: "增量更新", data: "文档切片、向量索引", health: 99.5, lastSync: "2026-07-10 20:00" },
  { system: "支付网关 (Stripe)", status: "待配置", protocol: "REST API", schedule: "-", data: "支付、退款", health: 0, lastSync: "-" }
];

function getHealthBar(h) {
  return h >= 99 ? "#16a34a" : h >= 97 ? "#2563eb" : h >= 90 ? "#d9a86c" : "#c45757";
}

// ── 模型用量 ──
const modelStats = [
  { label: "今日调用", value: "1,247", note: "较昨日 +12%", tone: "blue" },
  { label: "本月 Token", value: "3.2M", note: "预算用 64%", tone: "teal" },
  { label: "本月费用", value: "¥486", note: "预算 ¥750", tone: "amber" },
  { label: "平均响应", value: "1.8s", note: "P99: 4.2s", tone: "teal" }
];

const modelUsage = [
  { module: "采购AI分析", model: "gpt-4o-mini", calls: 456, tokens_in: "820K", tokens_out: "245K", cost: 18.2, avg_time: "2.1s", trend: "up" },
  { module: "知识库问答", model: "gpt-4o-mini", calls: 389, tokens_in: "650K", tokens_out: "180K", cost: 12.8, avg_time: "1.5s", trend: "up" },
  { module: "运营选品AI", model: "gpt-4o", calls: 78, tokens_in: "450K", tokens_out: "120K", cost: 89.5, avg_time: "3.8s", trend: "down" },
  { module: "客服自动回复", model: "gpt-4o-mini", calls: 234, tokens_in: "380K", tokens_out: "95K", cost: 8.6, avg_time: "1.2s", trend: "up" },
  { module: "财务分析AI", model: "gpt-4o", calls: 23, tokens_in: "180K", tokens_out: "45K", cost: 32.1, avg_time: "4.5s", trend: "stable" },
  { module: "文本筛选解析", model: "gpt-4o-mini", calls: 67, tokens_in: "42K", tokens_out: "12K", cost: 1.2, avg_time: "0.8s", trend: "stable" }
];

const dailyUsage = [
  { date: "07-14", calls: 980, cost: 38 },
  { date: "07-15", calls: 1120, cost: 42 },
  { date: "07-16", calls: 1050, cost: 40 },
  { date: "07-17", calls: 890, cost: 35 },
  { date: "07-18", calls: 1340, cost: 52 },
  { date: "07-19", calls: 1560, cost: 58 },
  { date: "07-20", calls: 1247, cost: 48 }
];
const maxCalls = computed(() => Math.max(...dailyUsage.map(d => d.calls)));

function getTrendIcon(trend) {
  return { up: "📈", down: "📉", stable: "➡️" }[trend] || "";
}
</script>

<template>
  <div class="admin-page">
    <!-- Tab 切换 -->
    <div class="admin-tabs">
      <button v-for="t in tabs" :key="t.key" :class="['admin-tab', { active: activeTab === t.key }]" @click="activeTab = t.key">
        <SvgIcon :name="t.icon" size="16" />
        <span>{{ t.label }}</span>
      </button>
    </div>

    <!-- ====== 用户管理 ====== -->
    <template v-if="activeTab === 'users'">
      <SectionBlock title="👥 用户列表" subtitle="管理系统所有账号，包括员工、商家和外部合作方">
        <div class="toolbar">
          <input v-model="userSearch" placeholder="搜索用户姓名、角色或部门..." class="search-input" />
          <button class="btn-add">+ 新建用户</button>
        </div>
        <div class="user-table">
          <div class="user-thead">
            <span class="u-c u-name">姓名</span>
            <span class="u-c u-role">角色</span>
            <span class="u-c u-dept">部门</span>
            <span class="u-c u-email">邮箱</span>
            <span class="u-c u-status">状态</span>
            <span class="u-c u-login">最后登录</span>
            <span class="u-c u-action">操作</span>
          </div>
          <div v-for="u in filteredUsers" :key="u.id" class="user-trow">
            <span class="u-c u-name"><strong>{{ u.name }}</strong></span>
            <span class="u-c u-role"><span class="role-tag">{{ u.role }}</span></span>
            <span class="u-c u-dept">{{ u.department }}</span>
            <span class="u-c u-email">{{ u.email }}</span>
            <span class="u-c u-status">
              <span :class="['status-dot', u.status === '启用' ? 'on' : 'off']"></span>{{ u.status }}
            </span>
            <span class="u-c u-login">{{ u.lastLogin }}</span>
            <span class="u-c u-action">
              <button class="btn-sm">编辑</button>
              <button class="btn-sm danger">{{ u.status === '启用' ? '禁用' : '启用' }}</button>
            </span>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 角色权限 ====== -->
    <template v-if="activeTab === 'roles'">
      <SectionBlock title="🛡️ 角色与权限配置" subtitle="定义每个角色的菜单权限和数据范围">
        <div class="roles-grid">
          <div v-for="r in roles" :key="r.name" class="role-card">
            <div class="role-head">
              <strong>{{ r.name }}</strong>
              <span class="role-users">{{ r.users }} 人</span>
            </div>
            <p class="role-desc">{{ r.desc }}</p>
            <div class="role-perms">
              <span v-for="p in r.perms" :key="p" class="perm-tag">{{ p }}</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 日志监控 ====== -->
    <template v-if="activeTab === 'logs'">
      <SectionBlock title="📋 系统日志" subtitle="查看系统操作记录、自动化执行日志和告警信息">
        <div class="log-filters">
          <button v-for="lt in logTypes" :key="lt" :class="['log-filter-btn', { active: logFilter === lt }]" @click="logFilter = lt">
            {{ lt === 'all' ? '全部' : lt }}
          </button>
        </div>
        <div class="log-list">
          <div v-for="(l, i) in filteredLogs" :key="i" class="log-row">
            <span class="log-time">{{ l.time }}</span>
            <span class="log-level" :style="{ color: getLogColor(l.level) }">[{{ l.level }}]</span>
            <span class="log-user">{{ l.user }}</span>
            <span class="log-type-tag">{{ l.type }}</span>
            <span class="log-action"><strong>{{ l.action }}</strong></span>
            <span class="log-detail">{{ l.detail }}</span>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 字典管理 ====== -->
    <template v-if="activeTab === 'dict'">
      <SectionBlock title="📖 数据字典" subtitle="维护系统中使用的枚举值、分类和选项">
        <div class="dict-grid">
          <div v-for="g in dictGroups" :key="g.name" class="dict-card" @click="expandedDict = expandedDict === g.name ? '' : g.name">
            <div class="dict-head">
              <strong>{{ g.name }}</strong>
              <span class="dict-count">{{ g.count }} 项</span>
              <SvgIcon :name="expandedDict === g.name ? 'chevronDown' : 'chevronRight'" size="14" />
            </div>
            <div v-if="expandedDict === g.name" class="dict-items">
              <span v-for="item in g.items" :key="item" class="dict-item">{{ item }}</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 自动化配置 ====== -->
    <template v-if="activeTab === 'auto'">
      <SectionBlock title="⚡ 自动化规则" subtitle="配置系统的自动化触发规则、定时任务和预警阈值">
        <div class="auto-list">
          <div v-for="rule in autoRules" :key="rule.name" class="auto-card">
            <div class="auto-top">
              <div class="auto-info">
                <strong>{{ rule.name }}</strong>
                <span class="auto-schedule">⏰ {{ rule.schedule }}</span>
              </div>
              <span :class="['auto-status', rule.status === '启用' ? 'on' : 'off']">{{ rule.status }}</span>
            </div>
            <div class="auto-flow">
              <span class="flow-trigger">触发: {{ rule.trigger }}</span>
              <span class="flow-arrow">→</span>
              <span class="flow-action">动作: {{ rule.action }}</span>
            </div>
            <div class="auto-stats">
              <span>上次运行: {{ rule.lastRun }}</span>
              <span style="color:#16a34a">成功 {{ rule.success }}</span>
              <span style="color:#c45757">失败 {{ rule.fail }}</span>
              <span>成功率 {{ rule.success + rule.fail > 0 ? ((rule.success / (rule.success + rule.fail)) * 100).toFixed(1) : 0 }}%</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 集成接口 ====== -->
    <template v-if="activeTab === 'integration'">
      <SectionBlock title="🔗 外部系统集成" subtitle="管理对接的外部系统接口、同步策略和连接状态">
        <div class="integration-list">
          <div v-for="it in integrations" :key="it.system" class="integration-card">
            <div class="int-top">
              <strong>{{ it.system }}</strong>
              <span :class="['int-status', it.status === '已连接' ? 'connected' : 'pending']">{{ it.status }}</span>
            </div>
            <div class="int-meta">
              <span>协议: {{ it.protocol }}</span>
              <span>同步: {{ it.schedule }}</span>
              <span>数据: {{ it.data }}</span>
              <span>最近同步: {{ it.lastSync }}</span>
            </div>
            <div v-if="it.health > 0" class="int-health">
              <div class="health-bar"><div class="health-fill" :style="{ width: it.health + '%', background: getHealthBar(it.health) }"></div></div>
              <span class="health-text">可用率 {{ it.health }}%</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 模型用量 ====== -->
    <template v-if="activeTab === 'model'">
      <div class="model-stats-row">
        <div v-for="s in modelStats" :key="s.label" class="model-stat-card" :class="'ms-' + s.tone">
          <span class="ms-value">{{ s.value }}</span>
          <span class="ms-label">{{ s.label }}</span>
          <span class="ms-note">{{ s.note }}</span>
        </div>
      </div>

      <SectionBlock title="📊 各模块调用明细" subtitle="查看每个AI模块的调用次数、Token消耗和费用">
        <div class="model-table">
          <div class="mt-head">
            <span class="mt-c mt-module">模块</span>
            <span class="mt-c mt-model">模型</span>
            <span class="mt-c mt-calls">调用次数</span>
            <span class="mt-c mt-tokens">输入Token</span>
            <span class="mt-c mt-tokens">输出Token</span>
            <span class="mt-c mt-cost">费用</span>
            <span class="mt-c mt-time">平均耗时</span>
            <span class="mt-c mt-trend">趋势</span>
          </div>
          <div v-for="m in modelUsage" :key="m.module" class="mt-row">
            <span class="mt-c mt-module"><strong>{{ m.module }}</strong></span>
            <span class="mt-c mt-model"><code>{{ m.model }}</code></span>
            <span class="mt-c mt-calls">{{ m.calls }}</span>
            <span class="mt-c mt-tokens">{{ m.tokens_in }}</span>
            <span class="mt-c mt-tokens">{{ m.tokens_out }}</span>
            <span class="mt-c mt-cost">¥{{ m.cost }}</span>
            <span class="mt-c mt-time">{{ m.avg_time }}</span>
            <span class="mt-c mt-trend">{{ getTrendIcon(m.trend) }}</span>
          </div>
          <div class="mt-row mt-total">
            <span class="mt-c mt-module"><strong>合计</strong></span>
            <span class="mt-c mt-model">-</span>
            <span class="mt-c mt-calls"><strong>{{ modelUsage.reduce((a, m) => a + m.calls, 0) }}</strong></span>
            <span class="mt-c mt-tokens">-</span>
            <span class="mt-c mt-tokens">-</span>
            <span class="mt-c mt-cost"><strong>¥{{ modelUsage.reduce((a, m) => a + m.cost, 0).toFixed(1) }}</strong></span>
            <span class="mt-c mt-time">-</span>
            <span class="mt-c mt-trend">-</span>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock title="📈 近7日调用趋势" subtitle="每日AI调用量和费用变化">
        <div class="usage-chart">
          <div v-for="d in dailyUsage" :key="d.date" class="usage-bar-group">
            <div class="usage-bar-wrap">
              <div class="usage-bar" :style="{ height: (d.calls / maxCalls * 100) + '%' }">
                <span class="usage-bar-val">{{ d.calls }}</span>
              </div>
            </div>
            <span class="usage-bar-label">{{ d.date }}</span>
            <span class="usage-bar-cost">¥{{ d.cost }}</span>
          </div>
        </div>
      </SectionBlock>
    </template>
  </div>
</template>

<style scoped>
.admin-page { display: flex; flex-direction: column; gap: 20px; }

/* Tabs */
.admin-tabs { display: flex; gap: 4px; background: #fff; border-radius: 8px; padding: 4px; border: 1px solid #e8e8e8; flex-wrap: wrap; }
.admin-tab { display: flex; align-items: center; gap: 6px; padding: 10px 16px; border: none; background: none; border-radius: 6px; cursor: pointer; font-size: 13px; color: #666; transition: all .2s; }
.admin-tab:hover { background: #f5f5f5; }
.admin-tab.active { background: #2563eb; color: #fff; }

/* Toolbar */
.toolbar { display: flex; gap: 10px; margin-bottom: 16px; }
.search-input { flex: 1; padding: 8px 14px; border: 1px solid #ddd; border-radius: 6px; font-size: 13px; }
.btn-add { padding: 8px 16px; background: #2563eb; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-size: 13px; white-space: nowrap; }

/* 用户表格 */
.user-table { border: 1px solid #e8e8e8; border-radius: 8px; overflow: hidden; }
.user-thead, .user-trow { display: grid; grid-template-columns: .8fr 1fr 1fr 1.4fr .6fr 1.2fr 1fr; padding: 10px 16px; align-items: center; }
.user-thead { background: #f8f8f8; font-size: 12px; color: #999; }
.user-trow { border-top: 1px solid #f0f0f0; font-size: 13px; }
.user-trow:hover { background: #fafafa; }
.role-tag { padding: 2px 8px; background: #e8f0fe; color: #2563eb; border-radius: 4px; font-size: 12px; }
.status-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-right: 4px; }
.status-dot.on { background: #16a34a; }
.status-dot.off { background: #999; }
.btn-sm { padding: 3px 8px; border: 1px solid #ddd; background: #fff; border-radius: 4px; cursor: pointer; font-size: 12px; margin-right: 4px; }
.btn-sm:hover { background: #f5f5f5; }
.btn-sm.danger { color: #c45757; border-color: #c45757; }

/* 角色权限 */
.roles-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 14px; }
.role-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; }
.role-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.role-users { font-size: 12px; color: #999; background: #f0f0f0; padding: 2px 8px; border-radius: 10px; }
.role-desc { font-size: 12px; color: #666; margin-bottom: 10px; }
.role-perms { display: flex; flex-wrap: wrap; gap: 4px; }
.perm-tag { padding: 3px 8px; background: #f0f7ff; color: #2563eb; border-radius: 4px; font-size: 11px; }

/* 日志 */
.log-filters { display: flex; gap: 6px; margin-bottom: 14px; flex-wrap: wrap; }
.log-filter-btn { padding: 5px 14px; border: 1px solid #ddd; background: #fff; border-radius: 16px; cursor: pointer; font-size: 12px; transition: all .15s; }
.log-filter-btn.active { background: #2563eb; color: #fff; border-color: #2563eb; }
.log-list { display: flex; flex-direction: column; gap: 2px; }
.log-row { display: grid; grid-template-columns: 1.6fr .6fr .8fr .7fr 1.2fr 2fr; gap: 8px; padding: 8px 12px; font-size: 12px; border-radius: 4px; }
.log-row:hover { background: #fafafa; }
.log-time { color: #999; font-family: monospace; }
.log-user { color: #666; }
.log-type-tag { padding: 1px 6px; background: #f0f0f0; border-radius: 3px; text-align: center; font-size: 11px; }
.log-detail { color: #666; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 字典 */
.dict-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.dict-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 14px; cursor: pointer; transition: all .15s; }
.dict-card:hover { border-color: #2563eb; background: #fafbff; }
.dict-head { display: flex; align-items: center; gap: 8px; }
.dict-count { font-size: 12px; color: #999; margin-left: auto; }
.dict-items { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #f0f0f0; }
.dict-item { padding: 3px 8px; background: #f5f5f5; border-radius: 4px; font-size: 12px; }

/* 自动化 */
.auto-list { display: flex; flex-direction: column; gap: 12px; }
.auto-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; }
.auto-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.auto-info { display: flex; align-items: center; gap: 10px; }
.auto-schedule { font-size: 12px; color: #999; }
.auto-status { padding: 3px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.auto-status.on { background: #dcfce7; color: #16a34a; }
.auto-status.off { background: #f0f0f0; color: #999; }
.auto-flow { display: flex; align-items: center; gap: 8px; font-size: 13px; margin-bottom: 10px; flex-wrap: wrap; }
.flow-trigger { padding: 3px 8px; background: #fff3e0; color: #e65100; border-radius: 4px; font-size: 12px; }
.flow-arrow { color: #ccc; }
.flow-action { padding: 3px 8px; background: #e8f5e9; color: #2e7d32; border-radius: 4px; font-size: 12px; }
.auto-stats { display: flex; gap: 16px; font-size: 12px; color: #666; }

/* 集成接口 */
.integration-list { display: flex; flex-direction: column; gap: 12px; }
.integration-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; }
.int-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.int-status { padding: 3px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.int-status.connected { background: #dcfce7; color: #16a34a; }
.int-status.pending { background: #fff3cd; color: #856404; }
.int-meta { display: flex; flex-wrap: wrap; gap: 16px; font-size: 13px; color: #666; margin-bottom: 10px; }
.int-health { display: flex; align-items: center; gap: 10px; }
.health-bar { flex: 1; height: 5px; background: #f0f0f0; border-radius: 3px; max-width: 200px; }
.health-fill { height: 100%; border-radius: 3px; transition: width .5s; }
.health-text { font-size: 12px; color: #666; }

/* 模型用量 */
.model-stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
.model-stat-card { padding: 18px; border-radius: 10px; background: #fff; border: 1px solid #e8e8e8; border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 4px; }
.ms-blue { border-left-color: #2563eb; }
.ms-teal { border-left-color: #14786c; }
.ms-amber { border-left-color: #d9a86c; }
.ms-value { font-size: 24px; font-weight: 700; color: #1e293b; }
.ms-label { font-size: 12px; color: #888; }
.ms-note { font-size: 11px; color: #aaa; }

.model-table { border: 1px solid #e8e8e8; border-radius: 8px; overflow: hidden; }
.mt-head, .mt-row { display: grid; grid-template-columns: 1.5fr 1fr .8fr .8fr .8fr .6fr .7fr .5fr; padding: 10px 16px; align-items: center; font-size: 13px; }
.mt-head { background: #f8f8f8; font-size: 12px; color: #999; }
.mt-row { border-top: 1px solid #f0f0f0; }
.mt-row:hover { background: #fafafa; }
.mt-total { background: #f8fafc; border-top: 2px solid #e8e8e8; }
.mt-row code { padding: 2px 6px; background: #f0f0f0; border-radius: 3px; font-size: 11px; }

.usage-chart { display: flex; align-items: flex-end; gap: 16px; padding: 20px 10px; }
.usage-bar-group { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.usage-bar-wrap { height: 160px; width: 100%; display: flex; align-items: flex-end; justify-content: center; }
.usage-bar { width: 36px; background: linear-gradient(180deg, #2563eb, #60a5fa); border-radius: 4px 4px 0 0; position: relative; min-height: 8px; transition: height .5s; }
.usage-bar-val { position: absolute; top: -20px; left: 50%; transform: translateX(-50%); font-size: 11px; color: #2563eb; font-weight: 600; white-space: nowrap; }
.usage-bar-label { font-size: 11px; color: #999; }
.usage-bar-cost { font-size: 11px; color: #d9a86c; font-weight: 500; }
</style>
