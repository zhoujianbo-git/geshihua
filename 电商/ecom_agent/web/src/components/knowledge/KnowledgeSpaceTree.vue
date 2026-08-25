<script setup lang="ts">
import { computed, ref } from "vue";
import { BookOpen, ChevronDown, FileText, FolderOpen, Search } from "lucide-vue-next";

import type { KnowledgeDocument } from "./model";

const props = defineProps<{ documents: readonly KnowledgeDocument[]; selected: string; selectedTag: string }>();
const emit = defineEmits<{ select: [value: string]; "select-tag": [value: string] }>();
const query = ref("");

const categories = computed(() => {
  const map = new Map<string, number>();
  props.documents.forEach((document) => map.set(document.category, (map.get(document.category) ?? 0) + 1));
  return [...map].map(([name, count]) => ({ name, count }));
});
const tags = computed(() => [...new Set(props.documents.flatMap((document) => document.tags))]);
const visibleCategories = computed(() => {
  const keyword = query.value.trim().toLowerCase();
  return keyword
    ? categories.value.filter((category) => category.name.toLowerCase().includes(keyword)
      || props.documents.some((document) => document.category === category.name && document.tags.some((tag) => tag.toLowerCase().includes(keyword))))
    : categories.value;
});
</script>

<template>
  <aside class="panel knowledge-space-panel">
    <header><h2>知识空间</h2><ChevronDown :size="13" /></header>
    <label class="knowledge-tree-search"><Search :size="13" /><input v-model="query" type="search" placeholder="搜索分类或标签" /></label>
    <nav class="knowledge-tree-list">
      <button type="button" :class="{ active: selected === 'all' }" @click="emit('select', 'all')"><BookOpen :size="14" /><span>全部知识</span><em>{{ documents.length }}</em></button>
      <button v-for="category in visibleCategories" :key="category.name" type="button" :class="{ active: selected === category.name }" @click="emit('select', category.name)"><FolderOpen :size="14" /><span>{{ category.name }}</span><em>{{ category.count }}</em></button>
      <div v-if="selected !== 'all'" class="knowledge-tree-files"><span v-for="document in documents.filter((item) => item.category === selected)" :key="document.id"><FileText :size="12" />{{ document.title }}</span></div>
    </nav>
    <footer><strong>标签云</strong><div><button v-for="tag in tags" :key="tag" type="button" :class="{ active: selectedTag === tag }" @click="emit('select-tag', selectedTag === tag ? 'all' : tag)">{{ tag }}</button></div></footer>
  </aside>
</template>
