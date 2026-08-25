<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("tickets");
const statusFilter = ref("");
const typeFilter = ref("");

// ── 客服指标 ──
const serviceMetrics = [
  { label: "待处理工单", value: "8", note: "2个紧急", tone: "amber" },
  { label: "今日已处理", value: "15", note: "平均响应3.2min", tone: "teal" },
  { label: "客户满意度", value: "4.7", note: "5分制", tone: "teal" },
  { label: "一次性解决率", value: "82%", note: "+3%环比", tone: "teal" }
];

// ── 工单数据 ──
const tickets = ref([
  { id: "CS-20260703-01", type: "过敏反馈", customer: "王小姐", source: "在线客服", priority: "P1", status: "待处理", status_color: "#c45757", owner: "客服专员-小张", desc: "使用积雪草爽肤水后出现轻微过敏，要求退款", created: "07-03 09:15", updated: "07-03 09:15" },
  { id: "CS-20260703-02", type: "包裹破损", customer: "张先生", source: "电话", priority: "P1", status: "处理中", status_color: "#2563eb", owner: "客服专员-小李", desc: "收到的玻尿酸精华液瓶身破损，液体泄漏", created: "07-03 10:30", updated: "07-03 11:00" },
  { id: "CS-20260702-03", type: "退款申请", customer: "李女士", source: "在线客服", priority: "P2", status: "处理中", status_color: "#2563eb", owner: "客服专员-小张", desc: "哑光口红色号与描述不符，申请退款", created: "07-02 14:20", updated: "07-03 08:30" },
  { id: "CS-20260702-04", type: "售前咨询", customer: "赵先生", source: "在线客服", priority: "P3", status: "已关闭", status_color: "#14786c", owner: "客服专员-小王", desc: "咨询SPF50防晒霜是否适合敏感肌使用", created: "07-02 16:45", updated: "07-02 17:10" },
  { id: "CS-20260701-05", type: "物流查询", customer: "陈女士", source: "在线客服", priority: "P3", status: "已关闭", status_color: "#14786c", owner: "客服专员-小李", desc: "订单ORD-240628配送延迟，询问预计到达时间", created: "07-01 11:00", updated: "07-01 11:30" },
  { id: "CS-20260701-06", type: "投诉建议", customer: "周先生", source: "电话", priority: "P2", status: "待处理", status_color: "#c45757", owner: "客服专员-小张", desc: "对客服响应速度不满，要求改善", created: "07-01 15:30", updated: "07-01 15:30" },
  { id: "CS-20260630-07", type: "过敏反馈", customer: "吴女士", source: "邮件", priority: "P1", status: "处理中", status_color: "#2563eb", owner: "客服专员-小王", desc: "使用维C面膜后皮肤发红，附照片证据", created: "06-30 08:45", updated: "07-01 09:00" }
]);

const filteredTickets = computed(() => {
  return tickets.value.filter(t => {
    if (statusFilter.value && t.status !== statusFilter.value) return false;
    if (typeFilter.value && t.type !== typeFilter.value) return false;
    return true;
  });
});

const ticketTypes = computed(() => [...new Set(tickets.value.map(t => t.type))]);

// ── 快捷话术 ──
const templates = [
  { category: "售前", name: "产品成分咨询", content: "您好！感谢您的咨询。我们这款[产品名称]主要成分为[核心成分]，不含酒精/香精，适合[肤质类型]使用。如需详细成分表，我可以为您发送。" },
  { category: "售前", name: "发货时间", content: "您好！下单后我们会在24小时内安排发货，预计[2-3]天送达。如遇特殊情况会第一时间通知您。" },
  { category: "售后", name: "退款处理", content: "非常抱歉给您带来不便。您的退款申请已收到，我们会在[1-3]个工作日内处理。退款将原路返回至您的支付账户。" },
  { category: "售后", name: "过敏处理", content: "非常抱歉给您带来不适！请您先停用该产品。我们可以为您安排全额退款或换货，请问您更倾向哪种方式？如涉及医疗费用，请保留相关凭证。" },
  { category: "售后", name: "物流延误", content: "非常抱歉物流延迟给您带来困扰。我已联系物流方确认，您的包裹目前在[位置/状态]，预计[日期]送达。如超期未收到，我们会为您重新发货。" },
  { category: "投诉", name: "服务不满意", content: "非常抱歉我们的服务未达到您的期望。您的反馈我们非常重视，已经[改进措施]。为表达歉意，我们为您准备了[补偿方案]，希望能得到您的谅解。" }
];

// ── FAQ 热门问题 ──
const faqs = [
  { q: "防晒霜SPF50日常通勤够用吗？", a: "SPF50适合户外活动使用。日常通勤建议SPF30即可，更轻薄不闷痘。", hits: 234 },
  { q: "敏感肌可以用维C精华吗？", a: "建议先在耳后做皮试。我们的维C精华浓度温和，多数敏感肌客户反馈良好。", hits: 189 },
  { q: "面膜可以天天敷吗？", a: "建议每周2-3次，过度使用可能导致皮肤屏障受损。", hits: 156 },
  { q: "口红持久度怎么样？", a: "我们的哑光口红持久度约4-6小时，进食后建议补涂。", hits: 128 },
  { q: "如何查看物流信息？", a: "登录后在'我的订单'页面可以实时查看物流轨迹。", hits: 98 }
];

// ── 处理工单弹窗 ──
const showHandleModal = ref(false);
const handleTicket = ref(null);
const handleResponse = ref("");
const handleAction = ref("");

function openHandleModal(ticket) {
  handleTicket.value = ticket;
  handleResponse.value = "";
  handleAction.value = "";
  showHandleModal.value = true;
}

function submitHandle() {
  if (handleTicket.value) {
    handleTicket.value.status = "已关闭";
    handleTicket.value.status_color = "#14786c";
    handleTicket.value.updated = new Date().toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(/\//g, "-");
  }
  showHandleModal.value = false;
}

const priorityColors = { P1: "#c45757", P2: "#d9a86c", P3: "#2563eb" };
</script>

<template>
  <div class="service-page">
    <div class="tab-bar">
      <button class="tab-btn" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <SvgIcon name="dashboard" size="16" /> 客服概览
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'tickets' }" @click="activeTab = 'tickets'">
        <SvgIcon name="list" size="16" /> 工单管理
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'templates' }" @click="activeTab = 'templates'">
        <SvgIcon name="fileText" size="16" /> 话术库
      </button>
      <button class="tab-btn" :class="{ active: activeTab === 'faq' }" @click="activeTab = 'faq'">
        <SvgIcon name="knowledge" size="16" /> FAQ
      </button>
    </div>

    <!-- ═══ 客服概览 ═══ -->
    <section v-if="activeTab === 'overview'" class="tab-content">
      <div class="stats-row">
        <div v-for="m in serviceMetrics" :key="m.label" class="stat-card" :class="'stat-' + m.tone">
          <span class="stat-value">{{ m.value }}</span>
          <span class="stat-label">{{ m.label }}</span>
          <span class="stat-note">{{ m.note }}</span>
        </div>
      </div>
      <div class="two-col">
        <div class="panel">
          <h3><SvgIcon name="alertTriangle" size="16" color="#c45757" /> 紧急工单</h3>
          <div v-for="t in tickets.filter(t => t.priority === 'P1' && t.status !== '已关闭')" :key="t.id" class="urgent-ticket">
            <div class="ut-header">
              <code>{{ t.id }}</code>
              <span class="ut-type">{{ t.type }}</span>
            </div>
            <p class="ut-desc">{{ t.desc }}</p>
            <div class="ut-footer">
              <span>{{ t.customer }} · {{ t.source }}</span>
              <button class="btn-xs btn-danger" @click="openHandleModal(t)">处理</button>
            </div>
          </div>
          <div v-if="tickets.filter(t => t.priority === 'P1' && t.status !== '已关闭').length === 0" class="empty-state">无紧急工单</div>
        </div>
        <div class="panel">
          <h3><SvgIcon name="chart" size="16" color="#14786c" /> 工单类型分布</h3>
          <div class="type-dist">
            <div v-for="type in ticketTypes" :key="type" class="type-row">
              <span class="type-name">{{ type }}</span>
              <div class="type-bar-wrap">
                <div class="type-bar" :style="{ width: (tickets.filter(t => t.type === type).length / tickets.length * 100) + '%' }" />
              </div>
              <span class="type-count">{{ tickets.filter(t => t.type === type).length }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 工单管理 ═══ -->
    <section v-if="activeTab === 'tickets'" class="tab-content">
      <div class="panel">
        <div class="panel-header">
          <h3>客服工单</h3>
          <div class="filter-row">
            <select v-model="statusFilter" class="filter-select"><option value="">全部状态</option><option>待处理</option><option>处理中</option><option>已关闭</option></select>
            <select v-model="typeFilter" class="filter-select"><option value="">全部类型</option><option v-for="t in ticketTypes" :key="t" :value="t">{{ t }}</option></select>
          </div>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>工单号</th><th>类型</th><th>客户</th><th>来源</th><th>优先级</th><th>状态</th><th>处理人</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="t in filteredTickets" :key="t.id">
                <td><code>{{ t.id }}</code></td>
                <td>{{ t.type }}</td>
                <td>{{ t.customer }}</td>
                <td>{{ t.source }}</td>
                <td><span class="priority-badge" :style="{ background: priorityColors[t.priority] }">{{ t.priority }}</span></td>
                <td><span class="status-tag" :style="{ color: t.status_color, borderColor: t.status_color }">{{ t.status }}</span></td>
                <td class="cell-muted">{{ t.owner }}</td>
                <td>
                  <button v-if="t.status !== '已关闭'" class="btn-xs btn-primary" @click="openHandleModal(t)">处理</button>
                  <button class="btn-xs btn-ghost" @click="alert(t.desc)">详情</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ═══ 话术库 ═══ -->
    <section v-if="activeTab === 'templates'" class="tab-content">
      <div class="panel">
        <h3>快捷话术模板</h3>
        <p class="panel-desc">根据工单类型自动推荐的回复话术</p>
        <div class="template-list">
          <div v-for="(tpl, i) in templates" :key="i" class="template-card">
            <div class="tpl-header">
              <span class="tpl-category">{{ tpl.category }}</span>
              <strong>{{ tpl.name }}</strong>
            </div>
            <p class="tpl-content">{{ tpl.content }}</p>
            <button class="btn-xs btn-ghost" @click="navigator.clipboard.writeText(tpl.content).then(() => alert('已复制'))">
              <SvgIcon name="fileText" size="12" color="#2563eb" /> 复制
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ FAQ ═══ -->
    <section v-if="activeTab === 'faq'" class="tab-content">
      <div class="panel">
        <h3>热门FAQ</h3>
        <p class="panel-desc">客户最常咨询的问题及标准回答</p>
        <div class="faq-list">
          <div v-for="(f, i) in faqs" :key="i" class="faq-item">
            <div class="faq-q">
              <SvgIcon name="helpCircle" size="16" color="#2563eb" />
              <strong>{{ f.q }}</strong>
              <span class="faq-hits">{{ f.hits }}次</span>
            </div>
            <p class="faq-a">{{ f.a }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ 处理工单弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="showHandleModal && handleTicket" class="modal-overlay" @click.self="showHandleModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>处理工单 - {{ handleTicket.id }}</h3>
            <button class="modal-close" @click="showHandleModal = false">
              <SvgIcon name="close" size="18" />
            </button>
          </div>
          <div class="modal-body">
            <div class="handle-info">
              <div class="handle-row"><label>类型</label><span>{{ handleTicket.type }}</span></div>
              <div class="handle-row"><label>客户</label><span>{{ handleTicket.customer }}</span></div>
              <div class="handle-row"><label>描述</label><span>{{ handleTicket.desc }}</span></div>
              <div class="handle-row"><label>优先级</label><span class="priority-badge" :style="{ background: priorityColors[handleTicket.priority] }">{{ handleTicket.priority }}</span></div>
            </div>
            <div class="form-row">
              <label>处理方案</label>
              <select v-model="handleAction">
                <option value="">请选择</option>
                <option>全额退款</option><option>部分退款</option><option>换货</option>
                <option>补发</option><option>解释说明</option><option>转交处理</option>
              </select>
            </div>
            <div class="form-row">
              <label>回复内容</label>
              <textarea v-model="handleResponse" rows="4" placeholder="输入回复客户的内容..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="submitHandle">提交处理</button>
            <button class="secondary-button" @click="showHandleModal = false">取消</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.service-page { display: flex; flex-direction: column; gap: 16px; }

.tab-bar { display: flex; gap: 6px; }
.tab-btn { padding: 9px 18px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.7); cursor: pointer; font-size: 13px; display: flex; align-items: center; gap: 6px; transition: 160ms; }
.tab-btn.active { background: linear-gradient(135deg, #14786c, #17a698); color: #fff; border-color: transparent; }
.tab-btn.active svg { stroke: #fff; }
.tab-content { display: flex; flex-direction: column; gap: 16px; }

.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat-card { padding: 18px; border-radius: 14px; background: rgba(255,255,255,0.85); border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 4px; }
.stat-teal { border-left-color: #14786c; }
.stat-amber { border-left-color: #d9a86c; }
.stat-value { font-size: 26px; font-weight: 700; }
.stat-label { font-size: 12px; color: #888; }
.stat-note { font-size: 11px; color: #aaa; }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.panel { padding: 20px; border-radius: 14px; background: rgba(255,255,255,0.85); }
.panel h3 { margin: 0 0 12px; font-size: 15px; display: flex; align-items: center; gap: 8px; }
.panel-desc { font-size: 13px; color: #888; margin: -4px 0 14px; }
.panel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.filter-row { display: flex; gap: 8px; }
.filter-select { padding: 7px 12px; border-radius: 8px; border: 1px solid var(--line); font-size: 13px; }
.empty-state { text-align: center; padding: 32px; color: #999; }

.urgent-ticket { padding: 12px; border-radius: 10px; background: rgba(196,87,87,0.04); border: 1px solid rgba(196,87,87,0.1); margin-bottom: 10px; }
.ut-header { display: flex; justify-content: space-between; margin-bottom: 4px; }
.ut-header code { font-size: 12px; }
.ut-type { font-size: 12px; color: #c45757; font-weight: 600; }
.ut-desc { font-size: 13px; margin: 4px 0; }
.ut-footer { display: flex; justify-content: space-between; align-items: center; }
.ut-footer span { font-size: 12px; color: #999; }

.type-dist { display: flex; flex-direction: column; gap: 10px; }
.type-row { display: grid; grid-template-columns: 80px 1fr 30px; align-items: center; gap: 8px; }
.type-name { font-size: 12px; }
.type-bar-wrap { height: 8px; background: #f0f0f0; border-radius: 4px; overflow: hidden; }
.type-bar { height: 100%; border-radius: 4px; background: linear-gradient(90deg, #14786c, #17a698); }
.type-count { font-size: 12px; color: #888; text-align: right; }

.priority-badge { display: inline-block; padding: 3px 10px; border-radius: 8px; color: #fff; font-size: 11px; font-weight: 600; }
.status-tag { display: inline-block; padding: 3px 10px; border-radius: 8px; border: 1px solid; font-size: 11px; font-weight: 600; }
.cell-muted { color: #999; font-size: 12px; }

.btn-xs { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 12px; margin-right: 4px; }
.btn-primary { background: rgba(20,120,108,0.12); color: #14786c; font-weight: 600; }
.btn-ghost { background: rgba(37,99,235,0.06); color: #2563eb; display: inline-flex; align-items: center; gap: 4px; }
.btn-danger { background: rgba(196,87,87,0.1); color: #c45757; font-weight: 600; }

.template-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.template-card { padding: 16px; border-radius: 12px; background: #fff; border: 1px solid rgba(0,0,0,0.06); }
.tpl-header { margin-bottom: 8px; }
.tpl-category { display: inline-block; padding: 2px 8px; border-radius: 4px; background: rgba(20,120,108,0.08); color: #14786c; font-size: 11px; margin-right: 8px; }
.tpl-header strong { font-size: 14px; }
.tpl-content { font-size: 13px; color: #555; line-height: 1.6; margin: 0 0 10px; }

.faq-list { display: flex; flex-direction: column; gap: 12px; }
.faq-item { padding: 14px; border-radius: 10px; background: #fff; border: 1px solid rgba(0,0,0,0.06); }
.faq-q { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.faq-q strong { flex: 1; font-size: 14px; }
.faq-hits { font-size: 11px; color: #bbb; }
.faq-a { font-size: 13px; color: #666; margin: 0; padding-left: 24px; }

.handle-info { margin-bottom: 14px; }
.handle-row { display: flex; gap: 8px; padding: 6px 0; border-bottom: 1px solid rgba(0,0,0,0.04); }
.handle-row label { font-size: 12px; color: #999; min-width: 50px; font-weight: 600; }
.handle-row span { font-size: 13px; }
.form-row { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
.form-row label { font-size: 12px; font-weight: 600; color: #666; }
.form-row select, .form-row textarea { padding: 9px 12px; border-radius: 8px; border: 1px solid var(--line); background: #fff; font-size: 13px; font-family: inherit; resize: vertical; }

@media (max-width: 768px) {
  .stats-row { grid-template-columns: repeat(2, 1fr); }
  .two-col { grid-template-columns: 1fr; }
  .template-list { grid-template-columns: 1fr; }
}
</style>
