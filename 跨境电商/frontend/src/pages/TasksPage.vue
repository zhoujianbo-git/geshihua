<script setup>
import { ref, computed, inject } from "vue";
import SectionBlock from "../components/SectionBlock.vue";
import MetricGrid from "../components/MetricGrid.vue";
import { roleTasks } from "../data/mockData";

const session = inject("session");

// ── 状态 ──
const statusFilter = ref("");
const sourceFilter = ref("");
const keyword = ref("");
const showCreateModal = ref(false);

// 新建任务表单
const newTaskForm = ref({ type: "", priority: "P2", desc: "", due: "" });

// ── 当前角色任务（可修改的本地副本）──
const localTasks = ref(JSON.parse(JSON.stringify(roleTasks)));

// 当前角色的任务列表
const currentRoleTasks = computed(() => {
  const role = session.role;
  return localTasks.value[role] || [];
});

// 过滤后任务
const filteredTasks = computed(() => {
  return currentRoleTasks.value.filter(t => {
    if (statusFilter.value && t.status !== statusFilter.value) return false;
    if (sourceFilter.value && t.source !== sourceFilter.value) return false;
    if (keyword.value) {
      const kw = keyword.value.toLowerCase();
      if (!t.taskNo.toLowerCase().includes(kw) && !t.type.includes(kw) && !t.desc.toLowerCase().includes(kw)) return false;
    }
    return true;
  });
});

// 任务统计
const taskMetrics = computed(() => {
  const tasks = currentRoleTasks.value;
  const pending = tasks.filter(t => t.status === "待处理" || t.status === "待审批").length;
  const processing = tasks.filter(t => t.status === "处理中").length;
  const highRisk = tasks.filter(t => t.priority === "P1").length;
  const systemGen = tasks.filter(t => t.source === "系统生成").length;
  return [
    { label: "待处理", value: pending, tone: "amber" },
    { label: "处理中", value: processing, tone: "teal" },
    { label: "P1高优先级", value: highRisk, tone: "red" },
    { label: "系统自动生成", value: systemGen, tone: "slate" }
  ];
});

// 优先级颜色
const priorityColors = { P1: "#c45757", P2: "#d9a86c", P3: "#14786c" };
const statusColors = { "待处理": "#999", "待审批": "#d9a86c", "处理中": "#2563eb", "高风险": "#c45757", "已完成": "#14786c" };

function handleStatusChange(task, newStatus) {
  task.status = newStatus;
}

function handleCreateTask() {
  if (!newTaskForm.value.type || !newTaskForm.value.desc) return;
  const role = session.role;
  const taskNo = `MAN-${Date.now().toString(36).toUpperCase()}`;
  localTasks.value[role].push({
    taskNo,
    type: newTaskForm.value.type,
    source: "手动创建",
    module: "当前模块",
    owner: role,
    status: "待处理",
    priority: newTaskForm.value.priority,
    due: newTaskForm.value.due || "—",
    desc: newTaskForm.value.desc
  });
  newTaskForm.value = { type: "", priority: "P2", desc: "", due: "" };
  showCreateModal.value = false;
}
</script>

<template>
  <SectionBlock title="任务中心" :subtitle="`当前角色「${session.role}」的任务：系统自动生成 + 手动创建`">
    <template #action>
      <button class="primary-button" @click="showCreateModal = true">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
        新建任务
      </button>
    </template>
    <MetricGrid :items="taskMetrics" />
  </SectionBlock>

  <SectionBlock title="筛选条件" subtitle="按状态、来源、关键词过滤当前角色的任务。">
    <div class="task-filter-bar">
      <input v-model="keyword" class="input" placeholder="关键词：任务编号 / 类型 / 描述" />
      <select v-model="statusFilter" class="input">
        <option value="">全部状态</option>
        <option value="待处理">待处理</option>
        <option value="待审批">待审批</option>
        <option value="处理中">处理中</option>
        <option value="高风险">高风险</option>
        <option value="已完成">已完成</option>
      </select>
      <select v-model="sourceFilter" class="input">
        <option value="">全部来源</option>
        <option value="系统生成">系统生成</option>
        <option value="手动创建">手动创建</option>
      </select>
    </div>
  </SectionBlock>

  <SectionBlock :title="`任务列表（${filteredTasks.length} 条）`" subtitle="支持查看、编辑状态、催办、归档。">
    <div class="table-wrap">
      <table class="table">
        <thead>
          <tr>
            <th>任务编号</th>
            <th>任务类型</th>
            <th>来源</th>
            <th>优先级</th>
            <th>状态</th>
            <th>截止时间</th>
            <th>任务描述</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in filteredTasks" :key="t.taskNo">
            <td><code>{{ t.taskNo }}</code></td>
            <td><strong>{{ t.type }}</strong></td>
            <td>
              <span class="source-tag" :class="t.source === '系统生成' ? 'source-auto' : 'source-manual'">
                {{ t.source }}
              </span>
            </td>
            <td>
              <span class="priority-badge" :style="{ background: priorityColors[t.priority] || '#999' }">{{ t.priority }}</span>
            </td>
            <td>
              <span class="status-badge" :style="{ color: statusColors[t.status] || '#999', borderColor: statusColors[t.status] || '#999' }">{{ t.status }}</span>
            </td>
            <td class="cell-time">{{ t.due }}</td>
            <td class="cell-desc">{{ t.desc }}</td>
            <td class="cell-actions">
              <button v-if="t.status === '待处理' || t.status === '待审批'" class="btn-sm btn-start" @click="handleStatusChange(t, '处理中')">开始处理</button>
              <button v-if="t.status === '处理中'" class="btn-sm btn-done" @click="handleStatusChange(t, '已完成')">完成</button>
              <button v-if="t.status !== '已完成'" class="btn-sm btn-urge" @click="alert('催办通知已发送')">催办</button>
            </td>
          </tr>
          <tr v-if="filteredTasks.length === 0">
            <td colspan="8" class="empty-state">当前角色暂无匹配任务</td>
          </tr>
        </tbody>
      </table>
    </div>
  </SectionBlock>

  <!-- 新建任务弹窗 -->
  <Teleport to="body">
    <div v-if="showCreateModal" class="modal-overlay" @click.self="showCreateModal = false">
      <div class="modal-box">
        <div class="modal-header">
          <h3>新建任务</h3>
          <button class="modal-close" @click="showCreateModal = false">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div class="modal-body">
          <p class="modal-desc">创建的任务将分配给当前角色「{{ session.role }}」</p>
          <div class="form-grid">
            <label class="form-field">
              <span>任务类型</span>
              <select v-model="newTaskForm.type" class="input">
                <option value="" disabled>请选择</option>
                <option value="补货申请">补货申请</option>
                <option value="临期处理">临期处理</option>
                <option value="供应商比价">供应商比价</option>
                <option value="订单跟进">订单跟进</option>
                <option value="成本异常">成本异常</option>
                <option value="其他">其他</option>
              </select>
            </label>
            <label class="form-field">
              <span>优先级</span>
              <select v-model="newTaskForm.priority" class="input">
                <option value="P1">P1 - 紧急</option>
                <option value="P2">P2 - 普通</option>
                <option value="P3">P3 - 低</option>
              </select>
            </label>
            <label class="form-field">
              <span>截止时间</span>
              <input v-model="newTaskForm.due" class="input" placeholder="例如：07-15 18:00" />
            </label>
            <label class="form-field" style="grid-column: 1 / -1;">
              <span>任务描述</span>
              <input v-model="newTaskForm.desc" class="input" placeholder="请描述任务内容" />
            </label>
          </div>
        </div>
        <div class="modal-footer">
          <button class="ghost-button" @click="showCreateModal = false">取消</button>
          <button class="primary-button" :disabled="!newTaskForm.type || !newTaskForm.desc" @click="handleCreateTask">创建任务</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.task-filter-bar {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr;
  gap: 10px;
}
.source-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
}
.source-auto {
  background: rgba(37, 99, 235, 0.1);
  color: #2563eb;
}
.source-manual {
  background: rgba(20, 120, 108, 0.1);
  color: #14786c;
}
.priority-badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 10px;
  color: #fff;
  font-size: 11px;
  font-weight: 600;
}
.status-badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 10px;
  border: 1px solid;
  font-size: 11px;
  font-weight: 600;
}
.cell-time {
  color: #999;
  font-size: 12px;
  white-space: nowrap;
}
.cell-desc {
  max-width: 260px;
  font-size: 12px;
  color: #666;
  line-height: 1.5;
  white-space: normal;
}
.cell-actions {
  display: flex;
  gap: 6px;
  white-space: nowrap;
}
.btn-sm {
  padding: 4px 10px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
  font-size: 12px;
  transition: opacity 160ms;
}
.btn-sm:hover { opacity: 0.85; }
.btn-start { background: rgba(37, 99, 235, 0.1); color: #2563eb; }
.btn-done { background: #14786c; color: #fff; }
.btn-urge { background: rgba(217, 168, 108, 0.15); color: #b8864a; }
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
@media (max-width: 1200px) {
  .task-filter-bar { grid-template-columns: 1fr; }
  .form-grid { grid-template-columns: 1fr; }
}
</style>
