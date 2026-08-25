<script setup>
import { ref, inject } from "vue";
import Tabs from "../components/Tabs.vue";
import KnowledgeDocList from "../components/KnowledgeDocList.vue";
import KnowledgeUpload from "../components/KnowledgeUpload.vue";
import OperationLog from "../components/OperationLog.vue";

const session = inject("session");

const tabs = [
  { key: "upload", label: "上传文档" },
  { key: "list", label: "文档检索" },
  { key: "log", label: "操作记录" }
];

const activeTab = ref("upload");
</script>

<template>
  <Tabs v-model="activeTab" :tabs="tabs" />

  <KnowledgeUpload v-if="activeTab === 'upload'" />
  <KnowledgeDocList v-else-if="activeTab === 'list'" />
  <section v-else-if="activeTab === 'log'" class="panel">
    <div class="panel-head">
      <div>
        <h3>操作记录</h3>
        <p class="section-note">知识库文档的增删改操作日志</p>
      </div>
    </div>
    <OperationLog />
  </section>
</template>
