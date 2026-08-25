<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronLeft, ChevronRight, FileText, Search, X } from "lucide-vue-next";

import { formatDateTime } from "@/utils/format";
import type { KnowledgeDocument } from "./model";

const props = defineProps<{ documents: readonly KnowledgeDocument[]; category: string; tag: string }>();
const emit = defineEmits<{ reset: []; delete: [document: KnowledgeDocument] }>();
const query = ref("");
const selected = ref<KnowledgeDocument | null>(null);
const fileType = ref("all");
const loadStatus = ref("all");
const sortMode = ref("recent");
const showMore = ref(false);

const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase();
  const items = props.documents.filter((document) => {
    if (props.category !== "all" && document.category !== props.category) return false;
    if (props.tag !== "all" && !document.tags.includes(props.tag)) return false;
    if (fileType.value === "markdown" && !/\.(md|markdown)$/i.test(document.fileName)) return false;
    if (fileType.value === "text" && !/\.txt$/i.test(document.fileName)) return false;
    if (loadStatus.value === "empty" && document.chunks > 0) return false;
    if (loadStatus.value === "loaded" && document.chunks === 0) return false;
    if (!keyword) return true;
    return [document.title, document.fileName, document.category, document.description, ...document.tags].some((value) => value.toLowerCase().includes(keyword));
  });
  return [...items].sort((a, b) => sortMode.value === "name"
    ? a.title.localeCompare(b.title, "zh-CN")
    : new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime());
});

function resetFilters(): void {
  query.value = "";
  fileType.value = "all";
  loadStatus.value = "all";
  sortMode.value = "recent";
  showMore.value = false;
  emit("reset");
}

function formatSize(bytes: number): string {
  return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`;
}
</script>

<template>
  <section class="panel knowledge-document-panel">
    <header><div><h2>知识内容浏览器</h2><span>共 {{ filtered.length }} 条知识源</span></div><label><Search :size="13" /><input v-model="query" type="search" placeholder="搜索文档标题、内容或标签" /></label></header>
    <div class="knowledge-document-filters">
      <select v-model="fileType" aria-label="文件类型"><option value="all">全部类型</option><option value="markdown">Markdown</option><option value="text">TXT</option></select>
      <select v-model="loadStatus" aria-label="加载状态"><option value="all">全部状态</option><option value="loaded">已加载</option><option value="empty">无索引片段</option></select>
      <button type="button" :class="{ active: showMore }" @click="showMore = !showMore">更多筛选</button>
      <span>{{ sortMode === 'recent' ? '按最近更新排序' : '按名称排序' }}</span>
      <div v-if="showMore" class="knowledge-more-filters">
        <label>排序方式<select v-model="sortMode"><option value="recent">最近更新</option><option value="name">文档名称</option></select></label>
        <button type="button" @click="resetFilters">重置全部筛选</button>
      </div>
    </div>
    <div class="knowledge-document-table-wrap">
      <table class="knowledge-document-table">
        <thead><tr><th>文档名称</th><th>分类</th><th>文件</th><th>状态</th><th>更新时间</th><th>大小</th><th>消费 Agent</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="document in filtered" :key="document.id">
            <td><span class="knowledge-doc-icon"><FileText :size="15" /></span><div><strong>{{ document.title }}</strong><small><i v-for="tag in document.tags" :key="tag">{{ tag }}</i></small></div></td>
            <td>{{ document.category }}</td><td>{{ document.fileName }}</td><td><span class="knowledge-loaded-chip">已加载</span></td><td>{{ formatDateTime(document.updatedAt) }}</td><td>{{ formatSize(document.size) }}</td><td>{{ document.consumers.length }}</td><td><button type="button" @click="selected = document">查看 <ChevronRight :size="11" /></button><button type="button" class="knowledge-doc-delete" @click="emit('delete', document)">删除</button></td>
          </tr>
          <tr v-if="filtered.length === 0"><td class="knowledge-document-empty" colspan="8">当前筛选条件下暂无知识文档</td></tr>
        </tbody>
      </table>
    </div>
    <footer><span>共 {{ filtered.length }} 条</span><div><button type="button" disabled><ChevronLeft :size="13" /></button><b>1</b><button type="button" disabled><ChevronRight :size="13" /></button></div></footer>

    <div v-if="selected" class="knowledge-detail-backdrop" @click.self="selected = null">
      <article class="knowledge-detail-card"><header><h3>知识文档详情</h3><button type="button" aria-label="关闭" @click="selected = null"><X :size="16" /></button></header><dl><div><dt>标题</dt><dd>{{ selected.title }}</dd></div><div><dt>文件</dt><dd>{{ selected.fileName }}</dd></div><div><dt>分类</dt><dd>{{ selected.category }}</dd></div><div><dt>内容说明</dt><dd>{{ selected.description }}</dd></div><div><dt>索引片段</dt><dd>{{ selected.chunks }}</dd></div><div><dt>消费 Agent</dt><dd>{{ selected.consumers.join("、") }}</dd></div></dl></article>
    </div>
  </section>
</template>
