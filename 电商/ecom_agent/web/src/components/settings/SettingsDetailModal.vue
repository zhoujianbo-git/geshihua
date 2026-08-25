<script setup lang="ts">
import { X } from "lucide-vue-next";

import type { SettingsDetail } from "./model";

defineProps<{ detail: SettingsDetail }>();
const emit = defineEmits<{ close: [] }>();
</script>

<template>
  <div class="settings-detail-backdrop" role="presentation" @click.self="emit('close')">
    <section class="settings-detail-card" role="dialog" aria-modal="true" :aria-label="detail.title">
      <header><div><h2>{{ detail.title }}</h2><p>{{ detail.description }}</p></div><button type="button" aria-label="关闭" @click="emit('close')"><X :size="18" /></button></header>
      <dl><div v-for="row in detail.rows" :key="row.label"><dt>{{ row.label }}</dt><dd>{{ row.value }}</dd></div></dl>
      <footer><button type="button" @click="emit('close')">关闭</button></footer>
    </section>
  </div>
</template>
