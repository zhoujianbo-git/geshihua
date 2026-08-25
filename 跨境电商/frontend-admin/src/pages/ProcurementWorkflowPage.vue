<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

// ── 左侧菜单 ──
const activeMenu = ref("workflow");
const menuItems = [
  { key: "home", label: "首页", icon: "home" },
  { key: "workflow", label: "工作流", icon: "workflow" },
  { key: "knowledge", label: "知识库", icon: "book" },
  { key: "data", label: "数据资产", icon: "database" },
  { key: "settings", label: "系统设置", icon: "settings" }
];

// ── 画布状态 ──
const showRunTest = ref(false);
const runResult = ref(null);

// ── 右侧面板 ──
const selectedNode = ref(null);
const nodeConfig = ref({
  triggerType: "schedule",
  dataSource: "inventory",
  processLogic: "ai_recommend",
  notifyTarget: "procurement_manager",
  enableAlert: true
});

// ── 新增飞书表单弹窗 ──
const showFormModal = ref(false);
const formData = ref({
  category: "",
  businessType: "restock",
  safetyStock: 7,
  skus: ""
});
const formNodes = ref([]);

function handleAddFormNode() {
  showFormModal.value = true;
}

function handleConfirmFormNode() {
  const nodeIndex = formNodes.value.length + 1;
  const baseY = 120 + (nodeIndex * 130);
  formNodes.value.push({
    id: `form-node-${Date.now()}`,
    type: "trigger",
    color: "#2563eb",
    title: `飞书表单触发 #${nodeIndex}`,
    subtitle: "自填表单",
    category: formData.value.category || "全品类",
    businessType: formData.value.businessType === "restock" ? "老品补货" : "新品上架备货",
    safetyStock: formData.value.safetyStock,
    desc: `品类：${formData.value.category || "全品类"}，${formData.value.businessType === "restock" ? "老品补货" : "新品上架备货"}`,
    dataSource: "飞书多维表格",
    x: 80,
    y: baseY,
    width: 200,
    height: 80
  });
  showFormModal.value = false;
  formData.value = { category: "", businessType: "restock", safetyStock: 7, skus: "" };
}

function handleDeleteFormNode(nodeId) {
  formNodes.value = formNodes.value.filter(n => n.id !== nodeId);
}

// ── 流程节点数据 ──
const workflowNodes = ref([
  {
    id: "node-1",
    type: "trigger",
    color: "#2563eb",
    title: "定时触发",
    subtitle: "每日 09:00",
    desc: "全品类在售商品自动巡检",
    detail: "传递筛选条件：品类、新品/老品、安全库存",
    dataSource: "定时任务调度器",
    x: 80, y: 100, width: 220, height: 90
  },
  {
    id: "node-2",
    type: "trigger",
    color: "#2563eb",
    title: "飞书表单人工触发",
    subtitle: "手动选择",
    desc: "手动勾选商品品类、选择业务类型",
    detail: "传递筛选条件：品类、新品/老品、安全库存",
    dataSource: "飞书多维表格",
    x: 80, y: 280, width: 220, height: 90
  },
  {
    id: "node-3",
    type: "action",
    color: "#10b981",
    title: "本地仓库",
    subtitle: "数据拉取",
    desc: "按筛选条件拉取实时库存、销量数值",
    detail: "输入：品类+业务类型 → 输出：库存量/销量/SKU列表",
    dataSource: "本地仓库数据库",
    x: 400, y: 190, width: 220, height: 90
  },
  {
    id: "node-4",
    type: "action",
    color: "#8b5cf6",
    title: "调用智能问答",
    subtitle: "AI计算",
    desc: "结合补货规则计算每款SKU建议采购量",
    detail: "向量库检索补货SOP + 实时数据 → 输出：SKU补货建议",
    dataSource: "知识Agent RAG + MySQL",
    x: 720, y: 190, width: 220, height: 90
  },
  {
    id: "node-5",
    type: "action",
    color: "#f97316",
    title: "飞书多维表格",
    subtitle: "写入采购单",
    desc: "自动写入一条完整采购记录（永久存档）",
    detail: "输出：采购单ID、单据链接、SKU明细",
    dataSource: "飞书多维表格 API",
    x: 1040, y: 190, width: 220, height: 90
  },
  {
    id: "node-6",
    type: "action",
    color: "#ef4444",
    title: "飞书消息推送",
    subtitle: "审批预警",
    desc: "抓取采购单链接，推送审批提醒给采购负责人",
    detail: "输入：采购单链接 → 输出：飞书卡片消息",
    dataSource: "飞书机器人 API",
    x: 1360, y: 190, width: 220, height: 90
  }
]);

// ── 运行结果筛选 ──
const filterTab = ref("all");
const runHistory = ref([
  {
    id: "RUN-20260711-001",
    trigger: "自动定时",
    time: "2026-07-11 09:00:12",
    status: "success",
    threshold: "可售天数 < 7天",
    recommendQty: "1,200 件",
    approvalStatus: "已审批"
  },
  {
    id: "RUN-20260711-002",
    trigger: "人工表单",
    time: "2026-07-11 10:30:05",
    status: "pending",
    threshold: "可售天数 < 14天",
    recommendQty: "800 件",
    approvalStatus: "待审批"
  },
  {
    id: "RUN-20260711-003",
    trigger: "自动定时",
    time: "2026-07-10 09:00:08",
    status: "success",
    threshold: "可售天数 < 7天",
    recommendQty: "1,500 件",
    approvalStatus: "已审批"
  }
]);

function handleNodeClick(node) {
  selectedNode.value = node;
}

function handleSaveWorkflow() {
  alert("流程已保存！");
}

function handleRunTest() {
  runResult.value = "运行中...";
  setTimeout(() => {
    runResult.value = "运行完成";
  }, 2000);
}
</script>

<template>
  <div class="workflow-editor">
    <!-- 左侧导航 -->
    <aside class="editor-sidebar">
      <div class="sidebar-header">
        <h1 class="sidebar-logo">AI 工作流</h1>
      </div>
      <nav class="sidebar-menu">
        <button
          v-for="item in menuItems"
          :key="item.key"
          class="menu-btn"
          :class="{ active: activeMenu === item.key }"
          @click="activeMenu = item.key"
        >
          <SvgIcon :name="item.icon" size="18" />
          <span>{{ item.label }}</span>
        </button>
      </nav>
    </aside>

    <!-- 中间画布 -->
    <main class="editor-canvas">
      <!-- 顶部操作栏 -->
      <header class="canvas-header">
        <div class="canvas-title">
          <h2>采购补货自动化工作流</h2>
          <span class="version-tag">v1.0</span>
        </div>
        <div class="canvas-actions">
          <button class="btn btn-outline" @click="handleRunTest">
            <SvgIcon name="play" size="16" />
            运行测试
          </button>
          <button class="btn btn-blue" @click="handleAddFormNode">
            <SvgIcon name="plus" size="16" />
            新增自填飞书表单
          </button>
          <button class="btn btn-primary" @click="handleSaveWorkflow">
            <SvgIcon name="save" size="16" />
            保存流程
          </button>
        </div>
      </header>

      <!-- 流程图画布 -->
      <div class="workflow-area">
        <svg class="workflow-svg" :viewBox="`0 0 ${1640 + formNodes.length * 50} ${420 + formNodes.length * 130}`">
          <!-- 连接线 -->
          <defs>
            <marker id="arrowhead" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">
              <polygon points="0 0, 10 4, 0 8" fill="#94a3b8" />
            </marker>
          </defs>
          <!-- 节点1(定时) → 节点3(ERP) -->
          <path d="M 300 145 L 400 235" stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" stroke-dasharray="6,3" />
          <!-- 节点2(表单) → 节点3(ERP) -->
          <path d="M 300 325 L 400 235" stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" stroke-dasharray="6,3" />
          <!-- 新增飞书表单节点 → 节点3(ERP) -->
          <path v-for="fn in formNodes" :key="'line-'+fn.id"
                :d="`M 300 ${fn.y + 45} L 400 235`"
                stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" stroke-dasharray="6,3" />
          <!-- 节点3 → 节点4 -->
          <path d="M 620 235 L 720 235" stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" />
          <!-- 节点4 → 节点5 -->
          <path d="M 940 235 L 1040 235" stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" />
          <!-- 节点5 → 节点6 -->
          <path d="M 1260 235 L 1360 235" stroke="#94a3b8" stroke-width="2" fill="none" marker-end="url(#arrowhead)" />

          <!-- 主流程节点 -->
          <g v-for="node in workflowNodes" :key="node.id"
             class="workflow-node"
             :transform="`translate(${node.x}, ${node.y})`"
             @click="handleNodeClick(node)">
            <rect x="0" y="0" :width="node.width" :height="node.height" rx="12"
                  :fill="node.color + '12'"
                  :stroke="node.color" stroke-width="2" />
            <circle cx="22" cy="22" r="9" :fill="node.color" />
            <text x="42" y="26" font-size="14" font-weight="600" fill="#1e293b">{{ node.title }}</text>
            <text x="42" y="43" font-size="11" fill="#64748b">{{ node.subtitle }}</text>
            <text x="18" y="60" font-size="11" fill="#94a3b8">{{ node.desc }}</text>
            <text x="18" y="76" font-size="10" fill="#cbd5e1">{{ node.detail }}</text>
            <text x="18" y="88" font-size="9" fill="#d4d4d8">📦 {{ node.dataSource }}</text>
          </g>

          <!-- 新增的飞书表单触发节点 -->
          <g v-for="fn in formNodes" :key="fn.id"
             class="workflow-node"
             :transform="`translate(${fn.x}, ${fn.y})`"
             @click="handleNodeClick(fn)">
            <rect x="0" y="0" :width="fn.width" :height="fn.height" rx="12"
                  fill="#2563eb12" stroke="#2563eb" stroke-width="2" stroke-dasharray="6,3" />
            <circle cx="22" cy="22" r="9" fill="#2563eb" />
            <text x="42" y="26" font-size="14" font-weight="600" fill="#1e293b">{{ fn.title }}</text>
            <text x="42" y="43" font-size="11" fill="#64748b">{{ fn.subtitle }}</text>
            <text x="18" y="60" font-size="11" fill="#94a3b8">{{ fn.desc }}</text>
            <text x="18" y="88" font-size="9" fill="#d4d4d8">📦 {{ fn.dataSource }}</text>
            <!-- 删除按钮 -->
            <circle :cx="fn.width - 16" cy="16" r="10" fill="#fee2e2" class="node-delete-btn" @click.stop="handleDeleteFormNode(fn.id)" />
            <text :x="fn.width - 20" y="20" font-size="12" fill="#ef4444" class="node-delete-btn" @click.stop="handleDeleteFormNode(fn.id)">×</text>
          </g>
        </svg>

        <!-- 新增节点按钮 -->
        <button class="add-node-btn" title="新增节点" @click="handleAddFormNode">
          <SvgIcon name="plus" size="20" />
        </button>
      </div>

      <!-- 底部运行结果面板 -->
      <section class="run-history">
        <div class="history-header">
          <h3>运行历史</h3>
          <div class="history-filters">
            <button class="filter-btn" :class="{ active: filterTab === 'all' }" @click="filterTab = 'all'">全部</button>
            <button class="filter-btn" :class="{ active: filterTab === 'schedule' }" @click="filterTab = 'schedule'">自动定时</button>
            <button class="filter-btn" :class="{ active: filterTab === 'manual' }" @click="filterTab = 'manual'">人工表单</button>
          </div>
        </div>
        <div class="history-table">
          <table>
            <thead>
              <tr>
                <th>运行ID</th>
                <th>触发方式</th>
                <th>运行时间</th>
                <th>库存阈值</th>
                <th>建议采购量</th>
                <th>审批状态</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="run in runHistory" :key="run.id">
                <td>{{ run.id }}</td>
                <td>{{ run.trigger }}</td>
                <td>{{ run.time }}</td>
                <td>{{ run.threshold }}</td>
                <td>{{ run.recommendQty }}</td>
                <td>{{ run.approvalStatus }}</td>
                <td>
                  <span class="status-badge" :class="run.status">
                    {{ run.status === 'success' ? '成功' : '待审批' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- 右侧配置面板 -->
    <aside class="editor-config">
      <div class="config-panel">
        <h3 class="config-title">节点配置</h3>
        <div class="config-form">
          <div class="form-group">
            <label>触发类型</label>
            <select v-model="nodeConfig.triggerType">
              <option value="schedule">定时触发</option>
              <option value="manual">手动表单</option>
              <option value="webhook">Webhook</option>
            </select>
          </div>
          <div class="form-group">
            <label>数据源</label>
            <select v-model="nodeConfig.dataSource">
              <option value="inventory">本地仓库库存</option>
              <option value="sales">销售数据</option>
              <option value="product">商品信息</option>
            </select>
          </div>
          <div class="form-group">
            <label>处理逻辑</label>
            <select v-model="nodeConfig.processLogic">
              <option value="ai_recommend">AI智能推荐</option>
              <option value="rule_based">规则引擎</option>
              <option value="manual">人工审批</option>
            </select>
          </div>
          <div class="form-group">
            <label>通知对象</label>
            <select v-model="nodeConfig.notifyTarget">
              <option value="procurement_manager">采购主管</option>
              <option value="operation_manager">运营经理</option>
              <option value="finance_manager">财务主管</option>
            </select>
          </div>
          <div class="form-group">
            <label class="switch-label">
              <span>启用异常预警</span>
              <label class="switch">
                <input type="checkbox" v-model="nodeConfig.enableAlert" />
                <span class="slider"></span>
              </label>
            </label>
          </div>

          <!-- 选中节点详情 -->
          <template v-if="selectedNode">
            <div class="config-divider" />
            <h4 class="config-subtitle">选中节点</h4>
            <div class="node-info-card">
              <p><strong>{{ selectedNode.title }}</strong></p>
              <p class="node-info-desc">{{ selectedNode.desc }}</p>
              <p class="node-info-detail" v-if="selectedNode.detail">{{ selectedNode.detail }}</p>
              <p class="node-info-source">📦 {{ selectedNode.dataSource }}</p>
            </div>
          </template>
        </div>
      </div>
    </aside>

    <!-- 新增飞书表单弹窗 -->
    <Teleport to="body">
      <div v-if="showFormModal" class="modal-overlay" @click.self="showFormModal = false">
        <div class="modal-box">
          <div class="modal-header">
            <h3>新增自填飞书表单触发</h3>
            <button class="modal-close" @click="showFormModal = false">
              <SvgIcon name="close" size="18" />
            </button>
          </div>
          <div class="modal-body">
            <div class="modal-form">
              <div class="form-group">
                <label>商品品类</label>
                <select v-model="formData.category">
                  <option value="">全品类</option>
                  <option value="skincare">护肤精华</option>
                  <option value="mask">面膜</option>
                  <option value="cleanser">洁面乳</option>
                  <option value="toner">爽肤水</option>
                  <option value="sunscreen">防晒</option>
                </select>
              </div>
              <div class="form-group">
                <label>业务类型</label>
                <select v-model="formData.businessType">
                  <option value="restock">老品补货</option>
                  <option value="new_product">新品上架备货</option>
                </select>
              </div>
              <div class="form-group">
                <label>安全库存天数</label>
                <input type="number" v-model.number="formData.safetyStock" min="1" max="90" />
              </div>
              <div class="form-group">
                <label>SKU范围（可选）</label>
                <input type="text" v-model="formData.skus" placeholder="如留空则自动巡检全品类" />
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" @click="showFormModal = false">取消</button>
            <button class="btn btn-blue" @click="handleConfirmFormNode">确认新增</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
/* 整体布局 */
.workflow-editor {
  display: flex;
  height: 100dvh;
  min-height: 680px;
  background: #f8fafc;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  overflow: hidden;
}

/* 左侧导航 */
.editor-sidebar {
  width: 184px;
  background: #fff;
  border-right: 1px solid #e2e8f0;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}

.sidebar-header {
  padding: 20px;
  border-bottom: 1px solid #f1f5f9;
}

.sidebar-logo {
  font-size: 18px;
  font-weight: 700;
  color: #1e293b;
  margin: 0;
}

.sidebar-menu {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.menu-btn {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border: none;
  background: transparent;
  border-radius: 8px;
  font-size: 13px;
  color: #64748b;
  cursor: pointer;
  transition: all 160ms;
  text-align: left;
}

.menu-btn:hover {
  background: #f1f5f9;
  color: #1e293b;
}

.menu-btn.active {
  background: #eff6ff;
  color: #2563eb;
  font-weight: 600;
}

.menu-btn.active svg {
  stroke: #2563eb;
}

/* 中间画布 */
.editor-canvas {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: #fafbfc;
}

.canvas-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: #fff;
  border-bottom: 1px solid #e2e8f0;
  gap: 12px;
  flex-wrap: wrap;
}

.canvas-title {
  display: flex;
  align-items: center;
  gap: 12px;
}

.canvas-title h2 {
  margin: 0;
  font-size: 18px;
  color: #1e293b;
}

.version-tag {
  padding: 2px 8px;
  border-radius: 12px;
  background: #f1f5f9;
  color: #64748b;
  font-size: 11px;
  font-weight: 500;
}

.canvas-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 160ms;
}

.btn-outline {
  border: 1px solid #e2e8f0;
  background: #fff;
  color: #64748b;
}

.btn-outline:hover {
  background: #f1f5f9;
  color: #1e293b;
}

.btn-primary {
  border: none;
  background: #2563eb;
  color: #fff;
}

.btn-primary:hover {
  background: #1d4ed8;
}

.btn-blue {
  border: none;
  background: #2563eb;
  color: #fff;
  box-shadow: 0 2px 8px rgba(37,99,235,0.2);
}

.btn-blue:hover {
  background: #1d4ed8;
  box-shadow: 0 4px 12px rgba(37,99,235,0.3);
}

/* 流程图画布 */
.workflow-area {
  flex: 1;
  position: relative;
  overflow: auto;
  background: #f8fafc;
  min-height: 360px;
  border-bottom: 1px solid #e2e8f0;
}

.workflow-svg {
  width: max(1640px, 100%);
  height: max(520px, 100%);
  display: block;
}

.workflow-node {
  cursor: pointer;
  transition: filter 160ms;
}

.workflow-node:hover {
  filter: drop-shadow(0 4px 8px rgba(0,0,0,0.1));
}

/* 新增节点按钮 */
.add-node-btn {
  position: fixed;
  right: 304px;
  top: 48%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: none;
  background: #fff;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  transition: all 160ms;
}

.add-node-btn:hover {
  background: #f1f5f9;
  color: #2563eb;
  box-shadow: 0 4px 12px rgba(0,0,0,0.15);
}

/* 运行历史 */
.run-history {
  background: #f1f5f9;
  border-top: 1px solid #e2e8f0;
  padding: 16px 24px;
  max-height: 220px;
  overflow: auto;
  flex-shrink: 0;
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.history-header h3 {
  margin: 0;
  font-size: 14px;
  color: #1e293b;
}

.history-filters {
  display: flex;
  gap: 6px;
}

.filter-btn {
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  background: #fff;
  color: #64748b;
  font-size: 12px;
  cursor: pointer;
  transition: all 160ms;
}

.filter-btn:hover {
  background: #f1f5f9;
}

.filter-btn.active {
  background: #2563eb;
  color: #fff;
  border-color: #2563eb;
}

.history-table table {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
}

.history-table th {
  padding: 10px 12px;
  background: #f8fafc;
  color: #64748b;
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  border-bottom: 1px solid #e2e8f0;
}

.history-table td {
  padding: 10px 12px;
  font-size: 12px;
  color: #334155;
  border-bottom: 1px solid #f1f5f9;
}

.history-table tr:last-child td {
  border-bottom: none;
}

.status-badge {
  padding: 3px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
}

.status-badge.success {
  background: #dcfce7;
  color: #16a34a;
}

.status-badge.pending {
  background: #fef3c7;
  color: #d97706;
}

/* 右侧配置面板 */
.editor-config {
  width: 304px;
  background: #fff;
  border-left: 1px solid #e2e8f0;
  flex-shrink: 0;
  overflow-y: auto;
}

.config-panel {
  padding: 20px;
}

.config-title {
  margin: 0 0 20px;
  font-size: 16px;
  color: #1e293b;
}

.config-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}

.form-group select {
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  background: #fff;
  font-size: 13px;
  color: #334155;
  cursor: pointer;
}

.form-group select:focus {
  outline: none;
  border-color: #2563eb;
}

/* 开关组件 */
.switch-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
}

.switch {
  position: relative;
  display: inline-block;
  width: 44px;
  height: 24px;
}

.switch input {
  opacity: 0;
  width: 0;
  height: 0;
}

.slider {
  position: absolute;
  inset: 0;
  background: #cbd5e1;
  border-radius: 12px;
  cursor: pointer;
  transition: all 160ms;
}

.slider:before {
  content: "";
  position: absolute;
  width: 18px;
  height: 18px;
  left: 3px;
  bottom: 3px;
  background: #fff;
  border-radius: 50%;
  transition: all 160ms;
}

input:checked + .slider {
  background: #2563eb;
}

input:checked + .slider:before {
  transform: translateX(20px);
}

/* 节点删除按钮 */
.node-delete-btn {
  cursor: pointer;
}
.node-delete-btn:hover {
  opacity: 0.7;
}

/* 节点信息卡片 */
.config-divider {
  height: 1px;
  background: #e2e8f0;
  margin: 4px 0;
}
.config-subtitle {
  margin: 0;
  font-size: 13px;
  color: #475569;
}
.node-info-card {
  padding: 12px;
  border-radius: 10px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}
.node-info-card p {
  margin: 4px 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}
.node-info-card strong {
  color: #1e293b;
  font-size: 13px;
}
.node-info-desc { color: #475569; }
.node-info-detail { color: #94a3b8; font-style: italic; }
.node-info-source { color: #cbd5e1; font-size: 11px !important; }

/* 弹窗 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.4);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}
.modal-box {
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.15);
  width: 480px;
  max-width: 90vw;
  overflow: hidden;
}

@media (max-width: 1180px) {
  .workflow-editor {
    display: grid;
    grid-template-columns: 160px minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr) auto;
  }

  .editor-sidebar {
    width: auto;
    grid-row: 1 / 3;
  }

  .editor-config {
    width: auto;
    grid-column: 2;
    border-left: 0;
    border-top: 1px solid #e2e8f0;
    max-height: 220px;
  }

  .add-node-btn {
    right: 24px;
  }
}

@media (max-width: 760px) {
  .workflow-editor {
    display: flex;
    flex-direction: column;
    min-height: 100dvh;
    overflow: auto;
  }

  .editor-sidebar,
  .editor-config {
    width: 100%;
    max-height: none;
  }

  .sidebar-menu {
    flex-direction: row;
    overflow-x: auto;
  }

  .canvas-header {
    padding: 14px;
  }

  .workflow-area {
    min-height: 420px;
  }

  .run-history {
    padding: 12px 14px;
  }
}
.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 24px;
  border-bottom: 1px solid #f1f5f9;
}
.modal-header h3 {
  margin: 0;
  font-size: 16px;
  color: #1e293b;
}
.modal-close {
  border: none;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
  padding: 4px;
  border-radius: 6px;
  display: flex;
  align-items: center;
}
.modal-close:hover {
  background: #f1f5f9;
  color: #64748b;
}
.modal-body {
  padding: 20px 24px;
}
.modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.modal-form .form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.modal-form label {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}
.modal-form select,
.modal-form input {
  padding: 9px 12px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  background: #fff;
  font-size: 13px;
  color: #334155;
}
.modal-form select:focus,
.modal-form input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37,99,235,0.1);
}
.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding: 16px 24px;
  border-top: 1px solid #f1f5f9;
}
</style>
