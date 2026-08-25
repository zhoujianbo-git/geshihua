<script setup lang="ts">
import { ref } from "vue";
import { Search } from "lucide-vue-next";

import { ApiError, searchKnowledge, type KnowledgeSearchResultItem } from "@/api";

const query = ref("");
const loading = ref(false);
const error = ref("");
const results = ref<KnowledgeSearchResultItem[]>([]);
const searched = ref(false);

async function runSearch(): Promise<void> {
  const q = query.value.trim();
  if (!q || loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    const data = await searchKnowledge(q);
    results.value = data.results;
  } catch (e) {
    results.value = [];
    error.value = e instanceof ApiError ? e.message : "检索失败";
  } finally {
    loading.value = false;
    searched.value = true;
  }
}
</script>

<template>
  <section class="panel knowledge-search-panel">
    <header><h2>检索测试</h2><span>输入问题，查看 RAG 召回片段</span></header>
    <label class="knowledge-search-input">
      <Search :size="13" />
      <input v-model="query" type="search" placeholder="如：退款几天到账" :disabled="loading" @keyup.enter="runSearch" />
      <button type="button" :disabled="loading || !query.trim()" @click="runSearch">{{ loading ? "检索中…" : "检索" }}</button>
    </label>
    <p v-if="error" class="inline-error" role="alert">{{ error }}</p>
    <div class="knowledge-search-results">
      <article v-for="(r, i) in results" :key="i" class="knowledge-search-result">
        <header><span class="knowledge-search-source">{{ r.source }}</span><em>score {{ r.score.toFixed(3) }}</em></header>
        <p>{{ r.content }}</p>
      </article>
      <p v-if="searched && !results.length && !error" class="knowledge-search-empty">未检索到相关片段</p>
    </div>
  </section>
</template>
