<script setup>
import { ref } from "vue";
import SectionBlock from "./SectionBlock.vue";
import { uploadKnowledgeFile, CATEGORIES } from "../api/knowledge.js";

const MAX_SIZE = 20 * 1024 * 1024;
const ACCEPT_TYPES = ".pdf,.md,.html,.mdx";

const file = ref(null);
const category = ref("");
const progress = ref(0);
const uploading = ref(false);

// 弹窗状态
const showModal = ref(false);
const modalType = ref("success"); // success | error
const modalMessage = ref("");

function handleFileChange(event) {
  const selected = event.target.files[0];
  if (selected) {
    file.value = selected;
  }
}

function openModal(text, type) {
  modalMessage.value = text;
  modalType.value = type;
  showModal.value = true;
}

function closeModal() {
  showModal.value = false;
}

function resetForm() {
  file.value = null;
  category.value = "";
  progress.value = 0;
  const input = document.getElementById("knowledge-file-input");
  if (input) input.value = "";
}

async function handleUpload() {
  if (!file.value) {
    openModal("请先选择文件", "error");
    return;
  }
  if (!category.value) {
    openModal("请选择文档分类", "error");
    return;
  }
  if (file.value.size > MAX_SIZE) {
    openModal("文件大小超过 20MB 限制", "error");
    return;
  }

  uploading.value = true;
  progress.value = 0;

  try {
    await uploadKnowledgeFile(file.value, category.value, (percent) => {
      progress.value = percent;
    });
    openModal(`「${file.value.name}」上传成功，后台正在同步到知识库`, "success");
    resetForm();
  } catch (err) {
    openModal(err.message, "error");
  } finally {
    uploading.value = false;
  }
}
</script>

<template>
  <SectionBlock
    title="上传知识文档"
    subtitle="支持 PDF、Markdown、HTML 等常见文档格式，文件大小建议不超过 20MB。"
  >
    <div class="upload-form">
      <label class="form-field">
        <span>文档分类</span>
        <select v-model="category" class="input">
          <option value="" disabled>请选择分类</option>
          <option v-for="cat in CATEGORIES" :key="cat.value" :value="cat.value">
            {{ cat.label }}
          </option>
        </select>
      </label>

      <label class="form-field">
        <span>选择文件</span>
        <input
          id="knowledge-file-input"
          type="file"
          :accept="ACCEPT_TYPES"
          @change="handleFileChange"
        />
      </label>

      <div v-if="file" class="file-preview">
        <strong>{{ file.name }}</strong>
        <small>{{ (file.size / 1024 / 1024).toFixed(2) }} MB</small>
      </div>

      <div v-if="progress > 0 && progress < 100" class="progress-bar">
        <div class="progress-fill" :style="{ width: `${progress}%` }" />
        <span>{{ progress }}%</span>
      </div>

      <button class="primary-button" :disabled="uploading" @click="handleUpload">
        {{ uploading ? "上传中..." : "开始上传" }}
      </button>
    </div>
  </SectionBlock>

  <!-- 结果弹窗 -->
  <Teleport to="body">
    <div v-if="showModal" class="modal-overlay" @click.self="closeModal">
      <div class="modal-box">
        <div class="modal-header">
          <h3>{{ modalType === "success" ? "上传成功" : "上传失败" }}</h3>
          <button class="modal-close" @click="closeModal">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
        <div class="modal-body">
          <div class="modal-status-icon" :class="modalType">
            <svg v-if="modalType === 'success'" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M22 11.08V12a10 10 0 11-5.93-9.14" />
              <polyline points="22 4 12 14.01 9 11.01" />
            </svg>
            <svg v-else width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10" />
              <line x1="15" y1="9" x2="9" y2="15" />
              <line x1="9" y1="9" x2="15" y2="15" />
            </svg>
          </div>
          <p class="modal-message">{{ modalMessage }}</p>
        </div>
        <div class="modal-footer">
          <button class="primary-button" @click="closeModal">确定</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-status-icon {
  display: flex;
  justify-content: center;
  margin-bottom: 16px;
}
.modal-status-icon.success {
  color: #14786c;
}
.modal-status-icon.error {
  color: #c45757;
}
.modal-message {
  text-align: center;
  font-size: 15px;
  color: #333;
  line-height: 1.6;
}
</style>
