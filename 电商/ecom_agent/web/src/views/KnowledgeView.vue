<script setup lang="ts">
import { onMounted, ref } from "vue";

import KnowledgeCitationPanel from "@/components/knowledge/KnowledgeCitationPanel.vue";
import KnowledgeDocumentTable from "@/components/knowledge/KnowledgeDocumentTable.vue";
import KnowledgeInsightSidebar from "@/components/knowledge/KnowledgeInsightSidebar.vue";
import KnowledgeMetricStrip from "@/components/knowledge/KnowledgeMetricStrip.vue";
import KnowledgePageHeader from "@/components/knowledge/KnowledgePageHeader.vue";
import KnowledgeSearchPanel from "@/components/knowledge/KnowledgeSearchPanel.vue";
import KnowledgeSpaceTree from "@/components/knowledge/KnowledgeSpaceTree.vue";
import { ApiError, deleteDocument, getKnowledgeDocuments, uploadDocument } from "@/api";
import { useConsoleData } from "@/composables/useConsoleData";
import type { KnowledgeDocument } from "@/types";

const { overview, agents, loading, refresh } = useConsoleData();
const selectedCategory = ref("all");
const selectedTag = ref("all");
const documents = ref<KnowledgeDocument[]>([]);
const documentsLoading = ref(false);
const documentsError = ref("");

async function refreshKnowledge(): Promise<void> {
  documentsLoading.value = true;
  documentsError.value = "";
  try {
    documents.value = await getKnowledgeDocuments();
  } catch (error) {
    documents.value = [];
    documentsError.value = error instanceof ApiError ? error.message : "知识文档读取失败";
  } finally {
    documentsLoading.value = false;
  }
}

async function refreshAll(): Promise<void> {
  await Promise.all([refresh(), refreshKnowledge()]);
}

function resetFilters(): void {
  selectedCategory.value = "all";
  selectedTag.value = "all";
}

const fileInput = ref<HTMLInputElement | null>(null);

function pickFile(): void {
  fileInput.value?.click();
}

async function handleUpload(event: Event): Promise<void> {
  const target = event.target as HTMLInputElement;
  const file = target.files?.[0];
  if (!file) return;
  documentsLoading.value = true;
  documentsError.value = "";
  try {
    await uploadDocument(file);
    await refreshKnowledge();
  } catch (error) {
    documentsError.value = error instanceof ApiError ? error.message : "上传失败";
  } finally {
    documentsLoading.value = false;
    target.value = "";
  }
}

async function handleCreate(): Promise<void> {
  const fileName = window.prompt("输入新文档文件名（含后缀，如 policy.md）");
  if (!fileName) return;
  const content = window.prompt("输入文档内容（支持 Markdown）");
  if (content === null) return;
  const file = new File([content], fileName, { type: "text/markdown" });
  documentsLoading.value = true;
  documentsError.value = "";
  try {
    await uploadDocument(file);
    await refreshKnowledge();
  } catch (error) {
    documentsError.value = error instanceof ApiError ? error.message : "新建失败";
  } finally {
    documentsLoading.value = false;
  }
}

async function handleDelete(document: KnowledgeDocument): Promise<void> {
  documentsLoading.value = true;
  documentsError.value = "";
  try {
    await deleteDocument(document.id);
    await refreshKnowledge();
  } catch (error) {
    documentsError.value = error instanceof ApiError ? error.message : "删除失败";
  } finally {
    documentsLoading.value = false;
  }
}

onMounted(refreshKnowledge);
</script>

<template>
  <div class="view-page knowledge-reference-view">
    <KnowledgePageHeader :loading="loading || documentsLoading" @refresh="refreshAll" @import="pickFile" @create="handleCreate" />
    <input ref="fileInput" type="file" accept=".md,.markdown,.txt,.pdf,.doc,.docx" hidden @change="handleUpload" />
    <p v-if="documentsError" class="inline-error" role="alert">{{ documentsError }}</p>
    <KnowledgeMetricStrip :documents="documents" :agents="agents" />

    <section class="knowledge-reference-workspace">
      <KnowledgeSpaceTree
        :documents="documents"
        :selected="selectedCategory"
        :selected-tag="selectedTag"
        @select="selectedCategory = $event"
        @select-tag="selectedTag = $event"
      />
      <KnowledgeDocumentTable :documents="documents" :category="selectedCategory" :tag="selectedTag" @reset="resetFilters" @delete="handleDelete" />
      <KnowledgeInsightSidebar :documents="documents" :agents="agents" :online="overview?.service.status === 'ok'" />
      <KnowledgeCitationPanel :documents="documents" :agents="agents" />
    </section>

    <KnowledgeSearchPanel />
  </div>
</template>
