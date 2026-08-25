<script setup lang="ts">
import type { Component } from "vue";
import { Info } from "lucide-vue-next";

withDefaults(
  defineProps<{
    label: string;
    value: string | number;
    detail: string;
    icon: Component;
    tone?: "blue" | "orange" | "red" | "green" | "violet";
  }>(),
  { tone: "blue" },
);
</script>

<template>
  <article class="metric-card">
    <div class="metric-icon" :class="tone">
      <component :is="icon" :size="27" :stroke-width="1.8" />
    </div>
    <div class="metric-copy">
      <p class="metric-label">{{ label }} <Info :size="13" :stroke-width="1.8" /></p>
      <span class="metric-detail">{{ detail }}</span>
    </div>
    <strong class="metric-value">{{ value }}</strong>
  </article>
</template>
