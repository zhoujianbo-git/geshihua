<script setup>
import { ref, inject, computed, onMounted } from "vue";
import SectionBlock from "../components/SectionBlock.vue";
import SvgIcon from "../components/SvgIcon.vue";
import {
  requestPermission,
  approvePermission,
  rejectPermission,
  getPendingPermissions,
  getMyPermissions,
  getMyCategories
} from "../api/knowledge.js";

const session = inject("session");
const isAdmin = computed(() => session.role === "管理员");

const mainTab = ref("business");
const mainTabs = [
  { key: "business", label: "业务审批", icon: "clipboard" },
  { key: "permission", label: "权限审批", icon: "shield" }
];

const bizTab = ref("restock");
const bizTabs = [
  { key: "restock", label: "补货审批", icon: "package", color: "#d9a86c" },
  { key: "budget", label: "预算审批", icon: "finance", color: "#2563eb" },
  { key: "promo", label: "促销审批", icon: "gift", color: "#a855f7" },
  { key: "refund", label: "退款审批", icon: "creditCard", color: "#c45757" }
];

const restockApprovals = [
  { id: "RS-20260710-001", sku: "SKU-00123", product: "玻尿酸保湿精华液 30ml", qty: 500, supplier: "广州美妆有限公司", cost: "¥12,500", applicant: "李采购", date: "2026-07-10", urgency: "紧急", status: "待审批", reason: "可售天数仅 5 天，日均销量 100+" },
  { id: "RS-20260710-002", sku: "SKU-00456", product: "维C亮白面膜 5片装", qty: 2000, supplier: "上海护肤工厂", cost: "¥18,000", applicant: "李采购", date: "2026-07-10", urgency: "高", status: "待审批", reason: "Prime Day 备货需求" },
  { id: "RS-20260709-003", sku: "SKU-00789", product: "防晒霜 SPF50+ 50ml", qty: 800, supplier: "深圳日化集团", cost: "¥24,000", applicant: "李采购", date: "2026-07-09", urgency: "中", status: "已通过", reason: "夏季热销品常规补货" },
  { id: "RS-20260708-004", sku: "SKU-00234", product: "积雪草爽肤水 150ml", qty: 300, supplier: "广州美妆有限公司", cost: "¥6,600", applicant: "李采购", date: "2026-07-08", urgency: "低", status: "已拒绝", reason: "库存充足，建议下周申请" }
];

const budgetApprovals = [
  { id: "BG-20260710-001", department: "运营部", title: "Prime Day 广告预算", amount: "¥50,000", period: "2026-07-12 ~ 07-13", applicant: "张运营", date: "2026-07-10", status: "待审批", detail: "用于 SP/SB 广告大促期间加投" },
  { id: "BG-20260709-002", department: "运营部", title: "新品推广预算", amount: "¥15,000", period: "2026-07-15 ~ 07-30", applicant: "张运营", date: "2026-07-09", status: "待审批", detail: "神经酰胺系列新品上市推广" },
  { id: "BG-20260708-003", department: "客服部", title: "客服系统升级预算", amount: "¥8,000", period: "2026 Q3", applicant: "刘客服", date: "2026-07-08", status: "已通过", detail: "智能客服插件年度授权费" },
  { id: "BG-20260705-004", department: "采购部", title: "Q3 采购周转金", amount: "¥200,000", period: "2026 Q3", applicant: "李采购", date: "2026-07-05", status: "已通过", detail: "第三季度采购预付款" }
];

const promoApprovals = [
  { id: "PM-20260710-001", title: "Prime Day 全场 8 折", type: "平台大促", products: 28, discount: "20% OFF", duration: "2026-07-12 ~ 07-13", applicant: "张运营", date: "2026-07-10", status: "待审批", impact: "预计让利 ¥12,000，拉动销售 ¥80,000+" },
  { id: "PM-20260709-002", title: "夏季防晒满减", type: "满减活动", products: 15, discount: "满200减30", duration: "2026-07-15 ~ 08-15", applicant: "张运营", date: "2026-07-09", status: "待审批", impact: "预计让利 ¥5,000，提升客单价 25%" },
  { id: "PM-20260708-003", title: "会员日 VIP 专享价", type: "会员活动", products: 20, discount: "额外 95 折", duration: "2026-07-20", applicant: "张运营", date: "2026-07-08", status: "已通过", impact: "预计让利 ¥2,000，提升会员复购率" },
  { id: "PM-20260706-004", title: "清仓临期品特卖", type: "清仓处理", products: 12, discount: "50% OFF", duration: "2026-07-08 ~ 07-15", applicant: "李采购", date: "2026-07-06", status: "已通过", impact: "回收库存成本 ¥8,500" }
];

const refundApprovals = [
  { id: "RF-20260710-001", order: "ORD-20260705-088", customer: "Sarah M.", product: "玻尿酸精华液 30ml", amount: "$18.99", reason: "商品破损，瓶身裂纹", applicant: "刘客服", date: "2026-07-10", status: "待审批", risk: "低" },
  { id: "RF-20260710-002", order: "ORD-20260703-056", customer: "田中太郎", product: "维C面膜 5片装 x2", amount: "¥3,200", reason: "过敏退货，附医院证明", applicant: "刘客服", date: "2026-07-10", status: "待审批", risk: "高" },
  { id: "RF-20260709-003", order: "ORD-20260701-032", customer: "John D.", product: "防晒霜 SPF50+", amount: "$24.99", reason: "物流丢件，超 30 天未收到", applicant: "刘客服", date: "2026-07-09", status: "已通过", risk: "中" },
  { id: "RF-20260707-004", order: "ORD-20260628-019", customer: "李明", product: "身体乳 250ml", amount: "¥89", reason: "不喜欢味道，7天无理由", applicant: "刘客服", date: "2026-07-07", status: "已拒绝", risk: "低" }
];

function getUrgencyColor(u) {
  return { "紧急": "#c45757", "高": "#d9a86c", "中": "#2563eb", "低": "#999" }[u] || "#666";
}
function getRiskColor(r) {
  return { "高": "#c45757", "中": "#d9a86c", "低": "#16a34a" }[r] || "#666";
}
function handleBizApprove(id) { alert("审批通过: " + id); }
function handleBizReject(id) { if (confirm("确认拒绝该申请？")) alert("已拒绝: " + id); }

const showRequestForm = ref(false);
const requestForm = ref({ target_category: "", data_scope: "public", reason: "", expire_hours: 24 });
const pendingRequests = ref([]);
const myRequests = ref([]);
const myCategories = ref(null);
const loading = ref(false);

const categoryOptions = [
  { value: "platform_rules", label: "平台规则" },
  { value: "operation_sop", label: "运营 SOP" },
  { value: "customer_service_faq", label: "客服话术" },
  { value: "compliance_docs", label: "合规文档" },
  { value: "logistics_rules", label: "物流规则" },
  { value: "procurement_inventory", label: "采购库存" },
  { value: "product_selection", label: "选品策略" },
  { value: "marketing_strategy", label: "营销策略" },
  { value: "pricing_strategy", label: "定价策略" },
  { value: "packaging_design", label: "包装设计" },
  { value: "brand_strategy", label: "品牌策略" },
  { value: "finance", label: "财务结算" },
  { value: "legal", label: "法务合规" },
  { value: "crm", label: "客户管理" },
  { value: "it", label: "IT 系统" },
  { value: "training", label: "培训资料" }
];

async function loadData() {
  loading.value = true;
  try {
    if (isAdmin.value) {
      const pending = await getPendingPermissions();
      pendingRequests.value = pending || [];
    } else {
      const my = await getMyPermissions();
      myRequests.value = my || [];
      const cats = await getMyCategories();
      myCategories.value = cats;
    }
  } catch (error) { console.error("加载权限数据失败:", error); }
  finally { loading.value = false; }
}

async function submitRequest() {
  if (!requestForm.value.target_category || !requestForm.value.reason) { alert("请填写完整信息"); return; }
  try {
    await requestPermission(requestForm.value.target_category, requestForm.value.data_scope, requestForm.value.reason, requestForm.value.expire_hours);
    alert("权限申请已提交");
    showRequestForm.value = false;
    requestForm.value = { target_category: "", data_scope: "public", reason: "", expire_hours: 24 };
    await loadData();
  } catch (error) { alert("提交失败: " + error.message); }
}

async function handleApprove(requestId) {
  if (!confirm("确认通过该权限申请？")) return;
  try { await approvePermission(requestId); alert("审批通过"); await loadData(); }
  catch (error) { alert("审批失败: " + error.message); }
}

async function handleReject(requestId) {
  if (!confirm("确认拒绝该权限申请？")) return;
  try { await rejectPermission(requestId); alert("已拒绝"); await loadData(); }
  catch (error) { alert("操作失败: " + error.message); }
}

function formatTime(isoString) { if (!isoString) return "-"; return new Date(isoString).toLocaleString("zh-CN"); }
function getStatusText(status) { return { pending: "待审批", approved: "已通过", rejected: "已拒绝" }[status] || status; }
function getStatusClass(status) { return { pending: "status-pending", approved: "status-approved", rejected: "status-rejected" }[status] || ""; }
function getBizStatusColor(s) { return { "待审批": "#d9a86c", "已通过": "#16a34a", "已拒绝": "#c45757" }[s] || "#666"; }

onMounted(() => { loadData(); });
</script>

<template>
  <div class="approvals-page">
    <div class="main-tabs">
      <button v-for="t in mainTabs" :key="t.key" :class="['main-tab', { active: mainTab === t.key }]" @click="mainTab = t.key">
        <SvgIcon :name="t.icon" size="16" />
        <span>{{ t.label }}</span>
      </button>
    </div>

    <template v-if="mainTab === 'business'">
      <div class="biz-tabs">
        <button v-for="t in bizTabs" :key="t.key" :class="['biz-tab', { active: bizTab === t.key }]" @click="bizTab = t.key" :style="bizTab === t.key ? { background: t.color, borderColor: t.color } : {}">
          <SvgIcon :name="t.icon" size="15" />
          <span>{{ t.label }}</span>
        </button>
      </div>

      <SectionBlock v-if="bizTab === 'restock'" title="补货审批" subtitle="审核采购专员提交的补货申请">
        <div class="approval-list">
          <div v-for="item in restockApprovals" :key="item.id" class="approval-card">
            <div class="ac-top">
              <div class="ac-info">
                <strong>{{ item.product }}</strong>
                <span class="ac-id">{{ item.id }}</span>
                <span class="urgency-tag" :style="{ background: getUrgencyColor(item.urgency) + '18', color: getUrgencyColor(item.urgency) }">{{ item.urgency }}</span>
              </div>
              <span class="biz-status" :style="{ color: getBizStatusColor(item.status) }">{{ item.status }}</span>
            </div>
            <div class="ac-body">
              <div class="ac-grid">
                <span>SKU: {{ item.sku }}</span>
                <span>数量: {{ item.qty }} 件</span>
                <span>供应商: {{ item.supplier }}</span>
                <span>成本: {{ item.cost }}</span>
              </div>
              <div class="ac-reason">原因: {{ item.reason }}</div>
            </div>
            <div class="ac-footer" v-if="item.status === '待审批'">
              <button class="btn-approve" @click="handleBizApprove(item.id)">通过</button>
              <button class="btn-reject" @click="handleBizReject(item.id)">拒绝</button>
            </div>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock v-if="bizTab === 'budget'" title="预算审批" subtitle="审核各部门提交的预算申请">
        <div class="approval-list">
          <div v-for="item in budgetApprovals" :key="item.id" class="approval-card">
            <div class="ac-top">
              <div class="ac-info">
                <strong>{{ item.title }}</strong>
                <span class="ac-id">{{ item.id }}</span>
                <span class="dept-tag">{{ item.department }}</span>
              </div>
              <span class="biz-status" :style="{ color: getBizStatusColor(item.status) }">{{ item.status }}</span>
            </div>
            <div class="ac-body">
              <div class="ac-grid">
                <span>金额: <strong>{{ item.amount }}</strong></span>
                <span>周期: {{ item.period }}</span>
                <span>申请人: {{ item.applicant }}</span>
              </div>
              <div class="ac-reason">说明: {{ item.detail }}</div>
            </div>
            <div class="ac-footer" v-if="item.status === '待审批'">
              <button class="btn-approve" @click="handleBizApprove(item.id)">通过</button>
              <button class="btn-reject" @click="handleBizReject(item.id)">拒绝</button>
            </div>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock v-if="bizTab === 'promo'" title="促销审批" subtitle="审核促销活动方案和折扣策略">
        <div class="approval-list">
          <div v-for="item in promoApprovals" :key="item.id" class="approval-card">
            <div class="ac-top">
              <div class="ac-info">
                <strong>{{ item.title }}</strong>
                <span class="ac-id">{{ item.id }}</span>
                <span class="type-tag">{{ item.type }}</span>
              </div>
              <span class="biz-status" :style="{ color: getBizStatusColor(item.status) }">{{ item.status }}</span>
            </div>
            <div class="ac-body">
              <div class="ac-grid">
                <span>商品数: {{ item.products }} 件</span>
                <span>折扣: {{ item.discount }}</span>
                <span>时间: {{ item.duration }}</span>
              </div>
              <div class="ac-reason">影响: {{ item.impact }}</div>
            </div>
            <div class="ac-footer" v-if="item.status === '待审批'">
              <button class="btn-approve" @click="handleBizApprove(item.id)">通过</button>
              <button class="btn-reject" @click="handleBizReject(item.id)">拒绝</button>
            </div>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock v-if="bizTab === 'refund'" title="退款审批" subtitle="审核客户退款和退货申请">
        <div class="approval-list">
          <div v-for="item in refundApprovals" :key="item.id" class="approval-card">
            <div class="ac-top">
              <div class="ac-info">
                <strong>{{ item.product }}</strong>
                <span class="ac-id">{{ item.id }}</span>
                <span class="risk-tag" :style="{ background: getRiskColor(item.risk) + '18', color: getRiskColor(item.risk) }">风险: {{ item.risk }}</span>
              </div>
              <span class="biz-status" :style="{ color: getBizStatusColor(item.status) }">{{ item.status }}</span>
            </div>
            <div class="ac-body">
              <div class="ac-grid">
                <span>订单: {{ item.order }}</span>
                <span>客户: {{ item.customer }}</span>
                <span>退款: {{ item.amount }}</span>
              </div>
              <div class="ac-reason">原因: {{ item.reason }}</div>
            </div>
            <div class="ac-footer" v-if="item.status === '待审批'">
              <button class="btn-approve" @click="handleBizApprove(item.id)">通过</button>
              <button class="btn-reject" @click="handleBizReject(item.id)">拒绝</button>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <template v-if="mainTab === 'permission'">
      <template v-if="isAdmin">
        <SectionBlock title="待审批权限申请" subtitle="审核员工提交的跨部门权限申请">
          <div v-if="loading" class="loading">加载中...</div>
          <div v-else-if="pendingRequests.length === 0" class="empty">暂无待审批申请</div>
          <div v-else class="request-list">
            <div v-for="req in pendingRequests" :key="req.request_id" class="request-card">
              <div class="request-header">
                <div class="request-info">
                  <strong>{{ req.user_id }}</strong>
                  <span :class="['status-badge', getStatusClass(req.status)]">{{ getStatusText(req.status) }}</span>
                </div>
                <div class="request-time">{{ formatTime(req.created_at) }}</div>
              </div>
              <div class="request-body">
                <div class="info-row"><span class="label">目标板块：</span><span class="value">{{ categoryOptions.find(c => c.value === req.target_category)?.label || req.target_category }}</span></div>
                <div class="info-row"><span class="label">数据范围：</span><span class="value">{{ req.data_scope === 'secret' ? '涉密数据' : '公开数据' }}</span></div>
                <div class="info-row"><span class="label">申请原因：</span><span class="value">{{ req.reason }}</span></div>
                <div class="info-row"><span class="label">有效时长：</span><span class="value">{{ req.expire_hours }} 小时</span></div>
              </div>
              <div class="request-actions">
                <button class="btn-primary" @click="handleApprove(req.request_id)">通过</button>
                <button class="btn-danger" @click="handleReject(req.request_id)">拒绝</button>
              </div>
            </div>
          </div>
        </SectionBlock>
      </template>
      <template v-else>
        <SectionBlock title="我的权限" subtitle="查看当前拥有的知识库访问权限">
          <div v-if="myCategories" class="my-categories">
            <div class="category-section"><h4>本职权限（永久）</h4><div class="category-tags"><span v-for="cat in myCategories.base_categories" :key="cat" class="category-tag">{{ categoryOptions.find(c => c.value === cat)?.label || cat }}</span></div></div>
            <div v-if="myCategories.approved_categories.length > 0" class="category-section"><h4>临时权限（审批通过）</h4><div class="category-tags"><span v-for="cat in myCategories.approved_categories" :key="cat" class="category-tag temp">{{ categoryOptions.find(c => c.value === cat)?.label || cat }}</span></div></div>
          </div>
        </SectionBlock>
        <SectionBlock title="申请跨部门权限" subtitle="提交临时权限申请，管理员审批后生效">
          <button v-if="!showRequestForm" class="btn-primary" @click="showRequestForm = true">新建权限申请</button>
          <div v-if="showRequestForm" class="request-form">
            <div class="form-group"><label>目标板块</label><select v-model="requestForm.target_category"><option value="">请选择</option><option v-for="cat in categoryOptions" :key="cat.value" :value="cat.value">{{ cat.label }}</option></select></div>
            <div class="form-group"><label>数据范围</label><select v-model="requestForm.data_scope"><option value="public">公开数据</option><option value="secret">涉密数据</option></select></div>
            <div class="form-group"><label>有效时长（小时）</label><input type="number" v-model="requestForm.expire_hours" min="1" max="720" /></div>
            <div class="form-group"><label>申请原因</label><textarea v-model="requestForm.reason" rows="3" placeholder="请说明申请权限的原因"></textarea></div>
            <div class="form-actions"><button class="btn-primary" @click="submitRequest">提交申请</button><button class="btn-secondary" @click="showRequestForm = false">取消</button></div>
          </div>
        </SectionBlock>
        <SectionBlock title="我的申请记录" subtitle="查看历史权限申请及审批状态">
          <div v-if="loading" class="loading">加载中...</div>
          <div v-else-if="myRequests.length === 0" class="empty">暂无申请记录</div>
          <div v-else class="request-list">
            <div v-for="req in myRequests" :key="req.request_id" class="request-card">
              <div class="request-header">
                <div class="request-info"><strong>{{ categoryOptions.find(c => c.value === req.target_category)?.label || req.target_category }}</strong><span :class="['status-badge', getStatusClass(req.status)]">{{ getStatusText(req.status) }}</span></div>
                <div class="request-time">{{ formatTime(req.created_at) }}</div>
              </div>
              <div class="request-body">
                <div class="info-row"><span class="label">数据范围：</span><span class="value">{{ req.data_scope === 'secret' ? '涉密数据' : '公开数据' }}</span></div>
                <div class="info-row"><span class="label">申请原因：</span><span class="value">{{ req.reason }}</span></div>
                <div class="info-row"><span class="label">有效时长：</span><span class="value">{{ req.expire_hours }} 小时</span></div>
                <div v-if="req.status === 'approved'" class="info-row"><span class="label">过期时间：</span><span class="value">{{ formatTime(req.expire_at) }}</span></div>
              </div>
            </div>
          </div>
        </SectionBlock>
      </template>
    </template>
  </div>
</template>

<style scoped>
.approvals-page { display: flex; flex-direction: column; gap: 20px; }
.main-tabs { display: flex; gap: 4px; background: #fff; border-radius: 8px; padding: 4px; border: 1px solid #e8e8e8; }
.main-tab { display: flex; align-items: center; gap: 6px; padding: 10px 20px; border: none; background: none; border-radius: 6px; cursor: pointer; font-size: 14px; color: #666; transition: all .2s; }
.main-tab:hover { background: #f5f5f5; }
.main-tab.active { background: #1a1a2e; color: #fff; }
.biz-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.biz-tab { display: flex; align-items: center; gap: 6px; padding: 8px 16px; border: 1px solid #e8e8e8; background: #fff; border-radius: 6px; cursor: pointer; font-size: 13px; color: #666; transition: all .2s; }
.biz-tab:hover { background: #f5f5f5; }
.biz-tab.active { color: #fff; border-color: transparent; }
.approval-list { display: flex; flex-direction: column; gap: 12px; }
.approval-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; background: #fff; }
.ac-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.ac-info { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.ac-id { font-size: 12px; color: #999; font-family: monospace; }
.urgency-tag, .risk-tag { padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }
.dept-tag, .type-tag { padding: 2px 8px; background: #f0f0f0; border-radius: 4px; font-size: 11px; color: #666; }
.biz-status { font-weight: 600; font-size: 13px; }
.ac-body { margin-bottom: 12px; }
.ac-grid { display: flex; flex-wrap: wrap; gap: 16px; font-size: 13px; color: #666; margin-bottom: 8px; }
.ac-reason { font-size: 13px; color: #888; padding: 6px 10px; background: #fafafa; border-radius: 4px; }
.ac-footer { display: flex; gap: 8px; }
.btn-approve { padding: 6px 16px; background: #16a34a; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 13px; }
.btn-approve:hover { background: #15803d; }
.btn-reject { padding: 6px 16px; background: #fff; color: #c45757; border: 1px solid #c45757; border-radius: 4px; cursor: pointer; font-size: 13px; }
.btn-reject:hover { background: #fef2f2; }
.loading, .empty { text-align: center; padding: 40px; color: #999; }
.request-list { display: flex; flex-direction: column; gap: 16px; }
.request-card { border: 1px solid #e0e0e0; border-radius: 8px; padding: 16px; background: #fff; }
.request-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.request-info { display: flex; align-items: center; gap: 12px; }
.request-time { font-size: 12px; color: #999; }
.request-body { display: flex; flex-direction: column; gap: 8px; margin-bottom: 16px; }
.info-row { display: flex; gap: 8px; }
.info-row .label { color: #666; min-width: 80px; }
.info-row .value { color: #333; }
.request-actions { display: flex; gap: 8px; }
.status-badge { padding: 2px 8px; border-radius: 4px; font-size: 12px; }
.status-pending { background: #fff3cd; color: #856404; }
.status-approved { background: #d4edda; color: #155724; }
.status-rejected { background: #f8d7da; color: #721c24; }
.my-categories { display: flex; flex-direction: column; gap: 20px; }
.category-section h4 { margin-bottom: 12px; color: #333; }
.category-tags { display: flex; flex-wrap: wrap; gap: 8px; }
.category-tag { padding: 6px 12px; background: #e3f2fd; color: #1976d2; border-radius: 4px; font-size: 14px; }
.category-tag.temp { background: #fff3e0; color: #f57c00; }
.request-form { display: flex; flex-direction: column; gap: 16px; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px; background: #fafafa; }
.form-group { display: flex; flex-direction: column; gap: 6px; }
.form-group label { font-weight: 500; color: #333; }
.form-group input, .form-group select, .form-group textarea { padding: 8px 12px; border: 1px solid #ddd; border-radius: 4px; font-size: 14px; }
.form-group textarea { resize: vertical; font-family: inherit; }
.form-actions { display: flex; gap: 8px; margin-top: 8px; }
.btn-primary { padding: 8px 16px; background: #1976d2; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 14px; }
.btn-primary:hover { background: #1565c0; }
.btn-danger { padding: 8px 16px; background: #d32f2f; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 14px; }
.btn-danger:hover { background: #c62828; }
.btn-secondary { padding: 8px 16px; background: #fff; color: #666; border: 1px solid #ddd; border-radius: 4px; cursor: pointer; font-size: 14px; }
.btn-secondary:hover { background: #f5f5f5; }
</style>
