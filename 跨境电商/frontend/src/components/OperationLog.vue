<script setup>
import { ref, onMounted } from "vue";
import { getOperationLogs } from "../api/knowledge.js";

const logs = ref([]);
const loading = ref(false);
const total = ref(0);
const error = ref("");

const actionLabels = {
  upload: { text: "上传", color: "#14786c" },
  sync: { text: "同步", color: "#2563eb" },
  delete: { text: "删除", color: "#c45757" }
};

async function fetchLogs() {
  loading.value = true;
  error.value = "";
  try {
    const data = await getOperationLogs(50, 0);
    logs.value = data?.logs || [];
    total.value = data?.total || 0;
  } catch (err) {
    error.value = err.message;
  } finally {
    loading.value = false;
  }
}

function formatTime(isoStr) {
  if (!isoStr) return "-";
  const d = new Date(isoStr);
  return d.toLocaleString("zh-CN", {
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

onMounted(fetchLogs);
</script>

<template>
  <div class="oplog-container">
    <div class="oplog-toolbar">
      <span class="oplog-count">共 {{ total }} 条操作记录</span>
      <button class="ghost-button" @click="fetchLogs" :disabled="loading">
        {{ loading ? "刷新中..." : "刷新" }}
      </button>
    </div>

    <p v-if="error" class="error-text">{{ error }}</p>

    <div v-if="loading && logs.length === 0" class="oplog-empty">
      <p>加载中...</p>
    </div>

    <div v-else-if="logs.length === 0" class="oplog-empty">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#ccc" stroke-width="1.5">
        <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
        <polyline points="14 2 14 8 20 8"/>
      </svg>
      <p>暂无操作记录</p>
    </div>

    <table v-else class="oplog-table">
      <thead>
        <tr>
          <th>时间</th>
          <th>操作</th>
          <th>文件名</th>
          <th>分类</th>
          <th>操作人</th>
          <th>详情</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="log in logs" :key="log.id">
          <td class="col-time">{{ formatTime(log.time) }}</td>
          <td>
            <span
              class="action-badge"
              :style="{ background: actionLabels[log.action]?.color || '#666' }"
            >
              {{ actionLabels[log.action]?.text || log.action }}
            </span>
          </td>
          <td class="col-file">{{ log.file_name || "-" }}</td>
          <td class="col-cat">{{ log.category || "-" }}</td>
          <td class="col-op">{{ log.operator || "-" }}</td>
          <td class="col-detail">{{ log.detail || "-" }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.oplog-container {
  padding: 0 4px;
}
.oplog-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.oplog-count {
  font-size: 13px;
  color: #666;
}
.oplog-empty {
  text-align: center;
  padding: 48px 0;
  color: #999;
}
.oplog-empty p {
  margin-top: 8px;
}
.oplog-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.oplog-table th {
  text-align: left;
  padding: 8px 10px;
  background: #f8f9fa;
  border-bottom: 2px solid #e5e7eb;
  color: #555;
  font-weight: 600;
  white-space: nowrap;
}
.oplog-table td {
  padding: 8px 10px;
  border-bottom: 1px solid #f0f0f0;
  color: #333;
}
.oplog-table tr:hover td {
  background: #fafbfc;
}
.col-time {
  white-space: nowrap;
  color: #888;
  font-size: 12px;
}
.col-file {
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.col-cat {
  font-size: 12px;
  color: #666;
}
.col-op {
  font-size: 12px;
}
.col-detail {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: #888;
}
.action-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  color: white;
  font-size: 11px;
  font-weight: 600;
}
</style>
