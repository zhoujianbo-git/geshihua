<script setup>
import { ref } from "vue";
import SectionBlock from "./SectionBlock.vue";
import DataTable from "./DataTable.vue";
import { searchKnowledge, syncKnowledge } from "../api/knowledge.js";

const searchQuery = ref("");
const results = ref([]);
const loading = ref(false);
const syncing = ref(false);
const error = ref("");

const columns = [
  { key: "content", title: "内容摘要" },
  { key: "source_file", title: "来源文件" },
  { key: "category", title: "分类" },
  { key: "security_level", title: "权限" },
  { key: "similarity_score", title: "相似度" }
];

async function handleSearch() {
  if (!searchQuery.value.trim()) return;
  loading.value = true;
  error.value = "";
  try {
    const data = await searchKnowledge(searchQuery.value, 5);
    results.value = Array.isArray(data) ? data : [];
  } catch (err) {
    if (err.name !== "AbortError" && err.name !== "CanceledError") {
      error.value = err.message;
    }
    results.value = [];
  } finally {
    loading.value = false;
  }
}

async function handleSync() {
  syncing.value = true;
  error.value = "";
  try {
    await syncKnowledge();
    alert("知识库同步成功");
  } catch (err) {
    error.value = err.message;
  } finally {
    syncing.value = false;
  }
}
</script>

<template>
  <SectionBlock
    title="文档检索"
    subtitle="输入关键词检索知识库内容，结果按向量相似度排序。"
  >
    <template #action>
      <button class="ghost-button" :disabled="syncing" @click="handleSync">
        {{ syncing ? "同步中..." : "手动同步" }}
      </button>
    </template>

    <div class="search-bar">
      <input
        v-model="searchQuery"
        class="input"
        placeholder="输入关键词，如：美妆标题规范"
        @keyup.enter="handleSearch"
      />
      <button class="primary-button" :disabled="loading" @click="handleSearch">
        {{ loading ? "检索中..." : "检索" }}
      </button>
    </div>

    <p v-if="error" class="error-text">{{ error }}</p>

    <p v-if="!loading && results.length" class="result-note">
      命中 {{ results.length }} 条片段。若多个问题总是命中同一文件，优先检查该分类是否只有少量有效文档或是否刚上传后未同步。
    </p>

    <DataTable :columns="columns" :rows="results">
      <template #cell-content="{ value }">
        <span class="cell-ellipsis" :title="value">{{ value }}</span>
      </template>
      <template #cell-similarity_score="{ value }">
        <span>{{ typeof value === "number" ? (value * 100).toFixed(1) + "%" : "-" }}</span>
      </template>
    </DataTable>
  </SectionBlock>
</template>

<style scoped>
.result-note {
  margin: 10px 0;
  color: #64748b;
  font-size: 12px;
}
</style>
