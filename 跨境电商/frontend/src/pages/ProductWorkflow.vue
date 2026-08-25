<script setup>
import { ref, computed, inject } from "vue";
import { productApplications } from "../data/mockData";

const session = inject("session");
const applications = ref(JSON.parse(JSON.stringify(productApplications)));

// ── 状态与筛选 ──
const statusFilter = ref("");
const keywordFilter = ref("");
const selectedApp = ref(null);
const showDetail = ref(false);

// 操作弹窗
const activeModal = ref(""); // submit | photo | write | review | list
const submitForm = ref({});
const feedbackText = ref("");
const detailDraft = ref("");
const materialsDraft = ref([]);
const newMaterialInput = ref("");
const reviewComment = ref("");
const listingNote = ref("");
const photoNotes = ref("");

// ── 状态配置 ──
const STATUS_CONFIG = {
  "待采购拍照": { color: "#d9a86c", step: 1 },
  "待运营编写": { color: "#2563eb", step: 2 },
  "待商家审核": { color: "#a855f7", step: 3 },
  "待上架": { color: "#14786c", step: 4 },
  "已上架": { color: "#999", step: 5 }
};

const ALL_STEPS = ["商家提交", "采购拍照", "运营编写", "商家审核", "批准上架"];

// ── 角色计算 ──
const isMerchant = computed(() => session?.role === "商家");
const isProcurement = computed(() => session?.role === "采购专员");
const isOperations = computed(() => session?.role === "运营专员");
const isAdmin = computed(() => session?.role === "管理员");

// ── 按角色过滤工单 ──
const filteredApps = computed(() => {
  return applications.value.filter(app => {
    if (statusFilter.value && app.status !== statusFilter.value) return false;
    if (keywordFilter.value) {
      const kw = keywordFilter.value.toLowerCase();
      if (!app.product_name.toLowerCase().includes(kw) && !app.id.includes(kw)) return false;
    }
    return true;
  });
});

// ── 统计 ──
const stats = computed(() => {
  const all = applications.value;
  return {
    total: all.length,
    pending_photo: all.filter(a => a.status === "待采购拍照").length,
    pending_write: all.filter(a => a.status === "待运营编写").length,
    pending_review: all.filter(a => a.status === "待商家审核").length,
    pending_list: all.filter(a => a.status === "待上架").length,
    listed: all.filter(a => a.status === "已上架").length
  };
});

// ── 打开详情 ──
function openDetail(app) {
  selectedApp.value = app;
  showDetail.value = true;
}

// ── 商家：提交新品 ──
function openSubmitModal() {
  submitForm.value = { product_name: "", category: "", description: "", specifications: "", target_price: 0, suggested_retail: 0 };
  activeModal.value = "submit";
}
function handleSubmitApplication() {
  const f = submitForm.value;
  if (!f.product_name || !f.category) return;
  const newApp = {
    id: `APP-${Date.now().toString().slice(-8)}-${String(applications.value.length + 1).padStart(3, "0")}`,
    product_name: f.product_name,
    category: f.category,
    status: "待采购拍照",
    description: f.description,
    specifications: f.specifications,
    target_price: Number(f.target_price),
    suggested_retail: Number(f.suggested_retail),
    submitted_by: session.name || "商家",
    submitted_at: new Date().toLocaleString("zh-CN"),
    real_photos: [],
    detail_content: "",
    materials: [],
    merchant_feedback: "",
    approval_note: "",
    timeline: [{ step: "商家提交申请", time: new Date().toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(/\//g, "-"), operator: session.name || "商家" }]
  };
  applications.value.unshift(newApp);
  activeModal.value = "";
}

// ── 采购：拍照上传 ──
function openPhotoModal(app) {
  selectedApp.value = app;
  photoNotes.value = "";
  activeModal.value = "photo";
}
function handlePhotoSubmit() {
  const app = selectedApp.value;
  app.real_photos = ["实图-正面.jpg", "实图-背面.jpg", "实图-质地.jpg"];
  app.status = "待运营编写";
  app.timeline.push({ step: "采购完成拍照", time: formatNow(), operator: session.name || "采购部" });
  activeModal.value = "";
  showDetail.value = false;
}

// ── 运营：编写详情 ──
function openWriteModal(app) {
  selectedApp.value = app;
  detailDraft.value = app.detail_content || "";
  materialsDraft.value = [...app.materials];
  newMaterialInput.value = "";
  activeModal.value = "write";
}
function addMaterial() {
  if (newMaterialInput.value.trim()) {
    materialsDraft.value.push(newMaterialInput.value.trim());
    newMaterialInput.value = "";
  }
}
function removeMaterial(idx) {
  materialsDraft.value.splice(idx, 1);
}
function handleWriteSubmit() {
  const app = selectedApp.value;
  app.detail_content = detailDraft.value;
  app.materials = [...materialsDraft.value];
  app.status = "待商家审核";
  app.timeline.push({ step: "运营提交素材", time: formatNow(), operator: session.name || "运营部" });
  activeModal.value = "";
  showDetail.value = false;
}

// ── 商家：审核素材 ──
function openReviewModal(app) {
  selectedApp.value = app;
  feedbackText.value = "";
  activeModal.value = "review";
}
function handleMerchantApprove() {
  const app = selectedApp.value;
  app.merchant_feedback = feedbackText.value || "审核通过";
  app.status = "待上架";
  app.timeline.push({ step: "商家审核通过", time: formatNow(), operator: session.name || "商家" });
  activeModal.value = "";
  showDetail.value = false;
}
function handleMerchantReject() {
  const app = selectedApp.value;
  app.merchant_feedback = feedbackText.value || "需要修改";
  app.status = "待运营编写";
  app.timeline.push({ step: "商家驳回修改", time: formatNow(), operator: session.name || "商家" });
  activeModal.value = "";
  showDetail.value = false;
}

// ── 运营：批准上架 ──
function openListingModal(app) {
  selectedApp.value = app;
  listingNote.value = "";
  activeModal.value = "list";
}
function handleListApproval() {
  const app = selectedApp.value;
  app.approval_note = listingNote.value || "审核通过，已上架";
  app.status = "已上架";
  app.timeline.push({ step: "已批准上架", time: formatNow(), operator: session.name || "运营部" });
  activeModal.value = "";
  showDetail.value = false;
}

// ── 工具 ──
function formatNow() {
  const d = new Date();
  return `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function currentStep(status) {
  return STATUS_CONFIG[status]?.step || 0;
}
</script>

<template>
  <div class="workflow-page">
    <!-- 统计卡片 -->
    <div class="wf-stats">
      <div class="stat-card"><span class="stat-num">{{ stats.total }}</span><span class="stat-label">全部工单</span></div>
      <div class="stat-card stat-amber"><span class="stat-num">{{ stats.pending_photo }}</span><span class="stat-label">待采购拍照</span></div>
      <div class="stat-card stat-blue"><span class="stat-num">{{ stats.pending_write }}</span><span class="stat-label">待运营编写</span></div>
      <div class="stat-card stat-purple"><span class="stat-num">{{ stats.pending_review }}</span><span class="stat-label">待商家审核</span></div>
      <div class="stat-card stat-teal"><span class="stat-num">{{ stats.pending_list }}</span><span class="stat-label">待上架</span></div>
      <div class="stat-card stat-gray"><span class="stat-num">{{ stats.listed }}</span><span class="stat-label">已上架</span></div>
    </div>

    <!-- 工具栏 -->
    <div class="wf-toolbar">
      <input v-model="keywordFilter" class="wf-search" placeholder="搜索商品名称/工单号..." />
      <select v-model="statusFilter" class="wf-select">
        <option value="">全部状态</option>
        <option v-for="s in Object.keys(STATUS_CONFIG)" :key="s" :value="s">{{ s }}</option>
      </select>
      <button v-if="isMerchant" class="primary-button" @click="openSubmitModal">+ 提交上架申请</button>
    </div>

    <!-- 工单列表 -->
    <div class="wf-list">
      <div v-for="app in filteredApps" :key="app.id" class="wf-card" @click="openDetail(app)">
        <div class="wf-card-header">
          <div>
            <span class="wf-id">{{ app.id }}</span>
            <span class="wf-status" :style="{ background: STATUS_CONFIG[app.status]?.color }">{{ app.status }}</span>
          </div>
          <span class="wf-date">{{ app.submitted_at }}</span>
        </div>
        <h4 class="wf-name">{{ app.product_name }}</h4>
        <div class="wf-meta">
          <span>分类：{{ app.category }}</span>
          <span>建议零售价：¥{{ app.suggested_retail }}</span>
          <span>提交人：{{ app.submitted_by }}</span>
        </div>
        <!-- 角色操作按钮 -->
        <div class="wf-actions" @click.stop>
          <button v-if="isProcurement && app.status === '待采购拍照'" class="btn-action btn-amber" @click="openPhotoModal(app)">上传实图</button>
          <button v-if="isOperations && app.status === '待运营编写'" class="btn-action btn-blue" @click="openWriteModal(app)">编写详情</button>
          <button v-if="isMerchant && app.status === '待商家审核'" class="btn-action btn-purple" @click="openReviewModal(app)">审核素材</button>
          <button v-if="(isOperations || isAdmin) && app.status === '待上架'" class="btn-action btn-teal" @click="openListingModal(app)">批准上架</button>
        </div>
      </div>
      <div v-if="filteredApps.length === 0" class="wf-empty">暂无匹配的工单</div>
    </div>

    <!-- ═══ 详情弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="showDetail && selectedApp" class="modal-overlay" @click.self="showDetail = false">
        <div class="modal-box modal-detail">
          <div class="modal-header">
            <h3>工单详情 - {{ selectedApp.id }}</h3>
            <button class="modal-close" @click="showDetail = false">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <!-- 进度条 -->
            <div class="wf-progress">
              <div v-for="(step, idx) in ALL_STEPS" :key="step" class="progress-step" :class="{ done: idx < currentStep(selectedApp.status), active: idx === currentStep(selectedApp.status) - 1 }">
                <div class="progress-dot">{{ idx < currentStep(selectedApp.status) ? '✓' : idx + 1 }}</div>
                <span class="progress-label">{{ step }}</span>
              </div>
              <div v-if="selectedApp.status === '已上架'" class="progress-step done">
                <div class="progress-dot">✓</div>
                <span class="progress-label">完成</span>
              </div>
            </div>

            <!-- 基本信息 -->
            <div class="detail-section">
              <h4>商品信息</h4>
              <div class="detail-grid">
                <div class="detail-item"><label>商品名称</label><span>{{ selectedApp.product_name }}</span></div>
                <div class="detail-item"><label>分类</label><span>{{ selectedApp.category }}</span></div>
                <div class="detail-item"><label>商品描述</label><span>{{ selectedApp.description }}</span></div>
                <div class="detail-item"><label>规格参数</label><span>{{ selectedApp.specifications }}</span></div>
                <div class="detail-item"><label>成本价</label><span>¥{{ selectedApp.target_price }}</span></div>
                <div class="detail-item"><label>建议零售价</label><span>¥{{ selectedApp.suggested_retail }}</span></div>
              </div>
            </div>

            <!-- 实图 -->
            <div v-if="selectedApp.real_photos.length" class="detail-section">
              <h4>采购实图（{{ selectedApp.real_photos.length }}张）</h4>
              <div class="photo-list">
                <div v-for="photo in selectedApp.real_photos" :key="photo" class="photo-chip">📷 {{ photo }}</div>
              </div>
            </div>

            <!-- 运营素材 -->
            <div v-if="selectedApp.detail_content || selectedApp.materials.length" class="detail-section">
              <h4>运营素材</h4>
              <div v-if="selectedApp.detail_content" class="detail-content-preview">
                <label>商品详情文案</label>
                <p>{{ selectedApp.detail_content }}</p>
              </div>
              <div v-if="selectedApp.materials.length" class="detail-materials">
                <label>素材清单</label>
                <div class="photo-list">
                  <span v-for="m in selectedApp.materials" :key="m" class="photo-chip">📄 {{ m }}</span>
                </div>
              </div>
            </div>

            <!-- 商家反馈 -->
            <div v-if="selectedApp.merchant_feedback" class="detail-section">
              <h4>商家反馈</h4>
              <p class="feedback-text">{{ selectedApp.merchant_feedback }}</p>
            </div>

            <!-- 流转时间线 -->
            <div class="detail-section">
              <h4>流转记录</h4>
              <div class="timeline">
                <div v-for="(t, i) in selectedApp.timeline" :key="i" class="timeline-item">
                  <div class="timeline-dot" />
                  <div class="timeline-content">
                    <strong>{{ t.step }}</strong>
                    <span>{{ t.time }} · {{ t.operator }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <!-- 详情底部操作 -->
          <div class="modal-footer">
            <button v-if="isProcurement && selectedApp.status === '待采购拍照'" class="primary-button" @click="showDetail = false; openPhotoModal(selectedApp)">上传实图</button>
            <button v-if="isOperations && selectedApp.status === '待运营编写'" class="primary-button" @click="showDetail = false; openWriteModal(selectedApp)">编写详情</button>
            <button v-if="isMerchant && selectedApp.status === '待商家审核'" class="primary-button" @click="showDetail = false; openReviewModal(selectedApp)">审核素材</button>
            <button v-if="(isOperations || isAdmin) && selectedApp.status === '待上架'" class="primary-button" @click="showDetail = false; openListingModal(selectedApp)">批准上架</button>
            <button class="secondary-button" @click="showDetail = false">关闭</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 商家：提交申请弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="activeModal === 'submit'" class="modal-overlay" @click.self="activeModal = ''">
        <div class="modal-box">
          <div class="modal-header">
            <h3>提交商品上架申请</h3>
            <button class="modal-close" @click="activeModal = ''">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <div class="form-row">
              <label>商品名称 *</label>
              <input v-model="submitForm.product_name" placeholder="如：玫瑰精油面膜 10片装" />
            </div>
            <div class="form-row-2col">
              <div class="form-row">
                <label>分类 *</label>
                <select v-model="submitForm.category">
                  <option value="">请选择</option>
                  <option>护肤品</option><option>精华液</option><option>面膜</option>
                  <option>彩妆</option><option>身体护理</option><option>洁面</option><option>香氛</option><option>套装</option>
                </select>
              </div>
              <div class="form-row">
                <label>建议零售价（¥）</label>
                <input v-model="submitForm.suggested_retail" type="number" placeholder="99" />
              </div>
            </div>
            <div class="form-row">
              <label>商品描述</label>
              <textarea v-model="submitForm.description" rows="3" placeholder="描述商品卖点、目标人群、特色配方等..." />
            </div>
            <div class="form-row">
              <label>规格参数</label>
              <input v-model="submitForm.specifications" placeholder="如：规格25ml/片，10片/盒；保质期24个月" />
            </div>
            <div class="form-row">
              <label>成本价（¥）</label>
              <input v-model="submitForm.target_price" type="number" placeholder="68" />
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="handleSubmitApplication">提交申请</button>
            <button class="secondary-button" @click="activeModal = ''">取消</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 采购：上传实图弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="activeModal === 'photo'" class="modal-overlay" @click.self="activeModal = ''">
        <div class="modal-box">
          <div class="modal-header">
            <h3>上传商品实图</h3>
            <button class="modal-close" @click="activeModal = ''">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <p class="modal-desc">请拍摄 <strong>{{ selectedApp?.product_name }}</strong> 的实物照片，包括正面、背面、质地等角度。</p>
            <div class="upload-zone" @click="handlePhotoSubmit">
              <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#999" stroke-width="1.5">
                <rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/>
                <polyline points="21 15 16 10 5 21"/>
              </svg>
              <span>点击上传实图（模拟）</span>
            </div>
            <div class="form-row">
              <label>拍照备注</label>
              <textarea v-model="photoNotes" rows="2" placeholder="如实物与描述差异说明..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="handlePhotoSubmit">提交实图，流转至运营</button>
            <button class="secondary-button" @click="activeModal = ''">取消</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 运营：编写详情弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="activeModal === 'write'" class="modal-overlay" @click.self="activeModal = ''">
        <div class="modal-box modal-wide">
          <div class="modal-header">
            <h3>编写商品详情 - {{ selectedApp?.product_name }}</h3>
            <button class="modal-close" @click="activeModal = ''">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <!-- 参考信息 -->
            <div class="ref-info">
              <span><strong>采购实图：</strong>{{ selectedApp?.real_photos?.length || 0 }}张</span>
              <span><strong>商品描述：</strong>{{ selectedApp?.description }}</span>
            </div>
            <div class="form-row">
              <label>商品详情文案</label>
              <textarea v-model="detailDraft" rows="5" placeholder="编写商品详情页文案，包括卖点、成分、使用方法等..." />
            </div>
            <div class="form-row">
              <label>素材清单</label>
              <div class="materials-edit">
                <div v-for="(m, idx) in materialsDraft" :key="idx" class="material-tag">
                  {{ m }}
                  <button class="tag-remove" @click="removeMaterial(idx)">×</button>
                </div>
                <div class="material-add">
                  <input v-model="newMaterialInput" placeholder="输入素材名称" @keydown.enter="addMaterial" />
                  <button class="btn-add-tag" @click="addMaterial">添加</button>
                </div>
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="handleWriteSubmit">提交素材，等待商家审核</button>
            <button class="secondary-button" @click="activeModal = ''">取消</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 商家：审核素材弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="activeModal === 'review'" class="modal-overlay" @click.self="activeModal = ''">
        <div class="modal-box modal-wide">
          <div class="modal-header">
            <h3>审核运营素材 - {{ selectedApp?.product_name }}</h3>
            <button class="modal-close" @click="activeModal = ''">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <div class="detail-section">
              <h4>商品详情文案</h4>
              <p class="content-preview">{{ selectedApp?.detail_content || '暂无内容' }}</p>
            </div>
            <div class="detail-section">
              <h4>素材清单</h4>
              <div class="photo-list">
                <span v-for="m in selectedApp?.materials" :key="m" class="photo-chip">📄 {{ m }}</span>
              </div>
            </div>
            <div class="detail-section">
              <h4>采购实图</h4>
              <div class="photo-list">
                <span v-for="p in selectedApp?.real_photos" :key="p" class="photo-chip">📷 {{ p }}</span>
              </div>
            </div>
            <div class="form-row">
              <label>审核意见</label>
              <textarea v-model="feedbackText" rows="3" placeholder="输入审核意见或修改建议..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="handleMerchantApprove">✓ 审核通过</button>
            <button class="danger-button" @click="handleMerchantReject">✗ 驳回修改</button>
            <button class="secondary-button" @click="activeModal = ''">取消</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ═══ 运营：批准上架弹窗 ═══ -->
    <Teleport to="body">
      <div v-if="activeModal === 'list'" class="modal-overlay" @click.self="activeModal = ''">
        <div class="modal-box">
          <div class="modal-header">
            <h3>批准商品上架</h3>
            <button class="modal-close" @click="activeModal = ''">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <p class="modal-desc">确认 <strong>{{ selectedApp?.product_name }}</strong> 审核通过，批准上架？</p>
            <div class="detail-grid">
              <div class="detail-item"><label>商家反馈</label><span>{{ selectedApp?.merchant_feedback }}</span></div>
              <div class="detail-item"><label>建议零售价</label><span>¥{{ selectedApp?.suggested_retail }}</span></div>
            </div>
            <div class="form-row">
              <label>上架备注</label>
              <textarea v-model="listingNote" rows="2" placeholder="可选备注..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="primary-button" @click="handleListApproval">确认上架</button>
            <button class="secondary-button" @click="activeModal = ''">取消</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.workflow-page { display: flex; flex-direction: column; gap: 16px; }

/* 统计 */
.wf-stats { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.stat-card { padding: 14px; border-radius: 12px; background: rgba(255,255,255,0.85); border-left: 4px solid #ddd; display: flex; flex-direction: column; gap: 4px; }
.stat-amber { border-left-color: #d9a86c; }
.stat-blue { border-left-color: #2563eb; }
.stat-purple { border-left-color: #a855f7; }
.stat-teal { border-left-color: #14786c; }
.stat-gray { border-left-color: #999; }
.stat-num { font-size: 22px; font-weight: 700; color: var(--text-strong); }
.stat-label { font-size: 12px; color: #888; }

/* 工具栏 */
.wf-toolbar { display: flex; gap: 10px; align-items: center; }
.wf-search { flex: 1; padding: 9px 14px; border-radius: 10px; border: 1px solid var(--line); background: #fff; font-size: 13px; }
.wf-select { padding: 9px 14px; border-radius: 10px; border: 1px solid var(--line); background: #fff; font-size: 13px; }

/* 工单卡片 */
.wf-list { display: flex; flex-direction: column; gap: 10px; }
.wf-card { padding: 16px 18px; border-radius: 12px; background: rgba(255,255,255,0.85); border: 1px solid rgba(0,0,0,0.05); cursor: pointer; transition: all 180ms; }
.wf-card:hover { box-shadow: 0 4px 16px rgba(0,0,0,0.06); transform: translateY(-1px); }
.wf-card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.wf-id { font-family: monospace; font-size: 12px; color: #999; margin-right: 8px; }
.wf-status { padding: 3px 10px; border-radius: 6px; color: #fff; font-size: 11px; font-weight: 600; }
.wf-date { font-size: 12px; color: #bbb; }
.wf-name { margin: 0 0 8px; font-size: 15px; }
.wf-meta { display: flex; gap: 16px; font-size: 12px; color: #888; margin-bottom: 10px; }
.wf-actions { display: flex; gap: 8px; margin-top: 8px; }
.btn-action { padding: 6px 16px; border-radius: 8px; border: none; cursor: pointer; font-size: 12px; font-weight: 600; color: #fff; transition: opacity 160ms; }
.btn-action:hover { opacity: 0.85; }
.btn-amber { background: #d9a86c; }
.btn-blue { background: #2563eb; }
.btn-purple { background: #a855f7; }
.btn-teal { background: #14786c; }
.wf-empty { text-align: center; padding: 40px; color: #999; }

/* 详情弹窗 */
.modal-detail { max-height: 85vh; overflow-y: auto; }
.modal-wide { width: min(600px, 92%); }

/* 进度条 */
.wf-progress { display: flex; align-items: flex-start; gap: 0; margin-bottom: 20px; padding: 0 8px; }
.progress-step { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; position: relative; }
.progress-step::after { content: ''; position: absolute; top: 14px; left: 50%; width: 100%; height: 2px; background: #e5e7eb; z-index: 0; }
.progress-step:last-child::after { display: none; }
.progress-step.done::after { background: #14786c; }
.progress-dot { width: 28px; height: 28px; border-radius: 50%; background: #e5e7eb; color: #999; display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700; z-index: 1; position: relative; }
.progress-step.done .progress-dot { background: #14786c; color: #fff; }
.progress-step.active .progress-dot { background: #2563eb; color: #fff; box-shadow: 0 0 0 4px rgba(37,99,235,0.2); }
.progress-label { font-size: 11px; color: #888; text-align: center; }
.progress-step.done .progress-label { color: #14786c; font-weight: 600; }

/* 详情区域 */
.detail-section { margin-bottom: 16px; }
.detail-section h4 { margin: 0 0 8px; font-size: 13px; color: var(--text-strong); padding-bottom: 6px; border-bottom: 1px solid rgba(0,0,0,0.06); }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.detail-item { display: flex; flex-direction: column; gap: 2px; }
.detail-item label { font-size: 11px; color: #999; font-weight: 600; }
.detail-item span { font-size: 13px; }
.content-preview { font-size: 13px; line-height: 1.6; color: #444; background: rgba(0,0,0,0.02); padding: 10px; border-radius: 8px; }
.feedback-text { font-size: 13px; color: #a855f7; font-weight: 500; }

.photo-list { display: flex; flex-wrap: wrap; gap: 6px; }
.photo-chip { padding: 4px 10px; border-radius: 6px; background: rgba(37,99,235,0.06); font-size: 12px; color: #2563eb; }

/* 时间线 */
.timeline { display: flex; flex-direction: column; gap: 0; }
.timeline-item { display: flex; gap: 12px; padding: 8px 0; position: relative; }
.timeline-item:not(:last-child)::before { content: ''; position: absolute; left: 7px; top: 24px; bottom: -8px; width: 2px; background: #e5e7eb; }
.timeline-dot { width: 16px; height: 16px; border-radius: 50%; background: #14786c; margin-top: 2px; flex-shrink: 0; }
.timeline-content { display: flex; flex-direction: column; }
.timeline-content strong { font-size: 13px; }
.timeline-content span { font-size: 11px; color: #999; }

/* 表单 */
.form-row { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
.form-row label { font-size: 12px; font-weight: 600; color: #666; }
.form-row input, .form-row select, .form-row textarea { padding: 9px 12px; border-radius: 8px; border: 1px solid var(--line); background: #fff; font-size: 13px; font-family: inherit; resize: vertical; }
.form-row textarea:focus, .form-row input:focus { border-color: #2563eb; outline: none; box-shadow: 0 0 0 2px rgba(37,99,235,0.1); }
.form-row-2col { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }

.upload-zone { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 32px; border: 2px dashed #ddd; border-radius: 12px; cursor: pointer; margin-bottom: 12px; transition: border-color 160ms; color: #999; font-size: 13px; }
.upload-zone:hover { border-color: #2563eb; color: #2563eb; }

.modal-desc { font-size: 13px; color: #666; margin-bottom: 14px; }
.modal-desc strong { color: var(--text-strong); }

.ref-info { display: flex; gap: 16px; font-size: 12px; color: #888; padding: 8px 12px; background: rgba(0,0,0,0.02); border-radius: 8px; margin-bottom: 14px; }

/* 素材编辑 */
.materials-edit { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.material-tag { display: flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 6px; background: rgba(20,120,108,0.08); color: #14786c; font-size: 12px; }
.tag-remove { border: none; background: none; color: #c45757; cursor: pointer; font-size: 14px; padding: 0 2px; }
.material-add { display: flex; gap: 4px; }
.material-add input { padding: 4px 8px; border-radius: 6px; border: 1px solid var(--line); font-size: 12px; width: 120px; }
.btn-add-tag { padding: 4px 10px; border-radius: 6px; border: none; background: #14786c; color: #fff; font-size: 12px; cursor: pointer; }

.danger-button { padding: 9px 20px; border-radius: 10px; border: none; background: rgba(196,87,87,0.1); color: #c45757; font-size: 13px; font-weight: 600; cursor: pointer; }
.danger-button:hover { background: rgba(196,87,87,0.18); }

@media (max-width: 768px) {
  .wf-stats { grid-template-columns: repeat(3, 1fr); }
  .form-row-2col { grid-template-columns: 1fr; }
  .detail-grid { grid-template-columns: 1fr; }
}
</style>
