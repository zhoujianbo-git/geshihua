<script setup>
import { computed, inject } from "vue";
import { useRouter } from "vue-router";
import SectionBlock from "../components/SectionBlock.vue";
import MetricGrid from "../components/MetricGrid.vue";
import SvgIcon from "../components/SvgIcon.vue";
import { roleDashboardData, roleTasks } from "../data/mockData";

const router = useRouter();
const session = inject("session");

// 当前角色的面板数据
const dashData = computed(() => roleDashboardData[session.role] || roleDashboardData["管理员"]);

// 当前角色的任务（取前5条）
const recentTasks = computed(() => {
  const tasks = roleTasks[session.role] || [];
  return tasks.slice(0, 5);
});

// 角色对应的快捷入口
const quickLinks = computed(() => {
  const map = {
    管理员: [
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "审核预警", path: "/approvals", icon: "approvals" },
      { label: "系统管理", path: "/admin", icon: "admin" }
    ],
    采购专员: [
      { label: "采购库存", path: "/procurement", icon: "procurement" },
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "审核预警", path: "/approvals", icon: "approvals" }
    ],
    运营专员: [
      { label: "运营中台", path: "/operations", icon: "operations" },
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "智能问答", path: "/chat", icon: "chat" }
    ],
    客服专员: [
      { label: "客服中心", path: "/service", icon: "service" },
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "智能问答", path: "/chat", icon: "chat" }
    ],
    物流专员: [
      { label: "订单物流", path: "/logistics", icon: "logistics" },
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "审核预警", path: "/approvals", icon: "approvals" }
    ],
    财务专员: [
      { label: "财务结算", path: "/finance", icon: "finance" },
      { label: "任务中心", path: "/tasks", icon: "tasks" },
      { label: "审核预警", path: "/approvals", icon: "approvals" }
    ],
    商家: [
      { label: "美妆商城", path: "/store", icon: "store" },
      { label: "商品上架", path: "/workflow", icon: "workflow" },
      { label: "智能问答", path: "/chat", icon: "chat" }
    ],
    客户: [
      { label: "美妆商城", path: "/store", icon: "store" },
      { label: "智能问答", path: "/chat", icon: "chat" }
    ]
  };
  return map[session.role] || map["管理员"];
});

// 预警级别颜色
const alertLevelColors = { "紧急": "#c45757", "警告": "#d9a86c", "提醒": "#2563eb" };

// 任务优先级/状态颜色
const priorityColors = { P1: "#c45757", P2: "#d9a86c", P3: "#14786c" };
const statusColors = { "待处理": "#999", "待审批": "#d9a86c", "处理中": "#2563eb", "高风险": "#c45757", "已完成": "#14786c" };
</script>

<template>
  <div class="dashboard-layout">
    <div class="dashboard-main">
      <!-- 欢迎条 -->
      <div class="welcome-bar">
        <div>
          <h2>{{ session.role }} 工作台</h2>
          <p class="welcome-note">欢迎回来，{{ session.name }}。以下是您的工作概览。</p>
        </div>
        <div class="quick-links">
          <button v-for="link in quickLinks" :key="link.path" class="quick-link-btn" @click="router.push(link.path)">
            <SvgIcon :name="link.icon" size="16" color="#14786c" />
            <span>{{ link.label }}</span>
          </button>
        </div>
      </div>

      <!-- 角色指标卡片 -->
      <SectionBlock :title="`${session.role} 核心指标`" subtitle="实时汇总当前角色关注的业务数据">
        <MetricGrid :items="dashData.metrics" />
      </SectionBlock>

      <!-- 预警信息 -->
      <SectionBlock title="实时预警" subtitle="系统自动检测的异常和风险事件">
        <div class="alert-list">
          <div v-for="(alert, idx) in dashData.alerts" :key="idx" class="alert-item">
            <span class="alert-level" :style="{ background: alertLevelColors[alert.level] || '#999' }">{{ alert.level }}</span>
            <div class="alert-content">
              <strong>{{ alert.title }}</strong>
              <p>{{ alert.desc }}</p>
            </div>
            <button class="btn-sm btn-handle" @click="router.push('/tasks')">去处理</button>
          </div>
          <div v-if="!dashData.alerts || dashData.alerts.length === 0" class="empty-state">暂无预警信息</div>
        </div>
      </SectionBlock>

      <!-- 我的任务 -->
      <SectionBlock :title="`我的任务（${recentTasks.length} 条）`" subtitle="系统自动生成 + 手动创建的任务">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>任务编号</th>
                <th>类型</th>
                <th>来源</th>
                <th>优先级</th>
                <th>状态</th>
                <th>截止时间</th>
                <th>描述</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in recentTasks" :key="t.taskNo">
                <td><code>{{ t.taskNo }}</code></td>
                <td><strong>{{ t.type }}</strong></td>
                <td>
                  <span class="source-tag" :class="t.source === '系统生成' ? 'source-auto' : 'source-manual'">{{ t.source }}</span>
                </td>
                <td><span class="priority-badge" :style="{ background: priorityColors[t.priority] || '#999' }">{{ t.priority }}</span></td>
                <td><span class="status-badge" :style="{ color: statusColors[t.status] || '#999', borderColor: statusColors[t.status] || '#999' }">{{ t.status }}</span></td>
                <td class="cell-time">{{ t.due }}</td>
                <td class="cell-desc">{{ t.desc }}</td>
                <td><button class="btn-handle-task" @click="router.push('/approvals')">处理</button></td>
              </tr>
              <tr v-if="recentTasks.length === 0">
                <td colspan="8" class="empty-state">暂无任务</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="dashboard-footer">
          <button class="ghost-button" @click="router.push('/tasks')">查看全部任务 →</button>
        </div>
      </SectionBlock>
    </div>
  </div>
</template>

<style scoped>
.dashboard-layout {
  display: flex;
  flex-direction: column;
  gap: 16px;
  flex: 1;
  min-height: 0;
}
.dashboard-main {
  display: grid;
  gap: 16px;
}

.welcome-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 24px;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(23,166,152,0.08), rgba(217,168,108,0.06));
  border: 1px solid rgba(255,255,255,0.8);
}
.welcome-bar h2 {
  margin: 0 0 4px;
  font-size: 22px;
}
.welcome-note {
  margin: 0;
  color: #677873;
  font-size: 13px;
}
.quick-links {
  display: flex;
  gap: 8px;
}
.quick-link-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  border: 1px solid rgba(0,0,0,0.08);
  background: rgba(255,255,255,0.8);
  cursor: pointer;
  font-size: 13px;
  transition: all 160ms ease;
}
.quick-link-btn:hover {
  background: #fff;
  border-color: rgba(20,120,108,0.3);
  box-shadow: 0 4px 12px rgba(0,0,0,0.06);
}
.link-icon { font-size: 16px; }

/* 预警列表 */
.alert-list { display: flex; flex-direction: column; gap: 10px; }
.alert-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 12px;
  background: rgba(255,255,255,0.7);
  border: 1px solid rgba(0,0,0,0.04);
}
.alert-level {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 8px;
  color: #fff;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}
.alert-content { flex: 1; }
.alert-content strong {
  display: block;
  font-size: 14px;
  margin-bottom: 2px;
}
.alert-content p {
  margin: 0;
  font-size: 12px;
  color: #666;
}
.btn-sm {
  padding: 5px 12px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
  font-size: 12px;
}
.btn-handle {
  background: rgba(37,99,235,0.1);
  color: #2563eb;
}

/* 任务表格标签 */
.source-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
}
.source-auto { background: rgba(37,99,235,0.1); color: #2563eb; }
.source-manual { background: rgba(20,120,108,0.1); color: #14786c; }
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
.cell-time { color: #999; font-size: 12px; white-space: nowrap; }
.cell-desc {
  max-width: 260px;
  font-size: 12px;
  color: #666;
  line-height: 1.5;
  white-space: normal;
}
.btn-handle-task {
  padding: 4px 12px;
  border-radius: 6px;
  border: 1px solid #2563eb;
  background: rgba(37,99,235,0.08);
  color: #2563eb;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms;
  white-space: nowrap;
}
.btn-handle-task:hover {
  background: #2563eb;
  color: #fff;
}
.dashboard-footer {
  margin-top: 12px;
  text-align: right;
}
</style>
