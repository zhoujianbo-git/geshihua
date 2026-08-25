<script setup>
defineProps({
  items: {
    type: Array,
    required: true
  }
});
</script>

<template>
  <div class="metric-grid">
    <article
      v-for="item in items"
      :key="item.label"
      :class="['metric-card', `tone-${item.tone || 'default'}`]"
    >
      <span>{{ item.label }}</span>
      <strong>{{ item.value }}</strong>
      <small v-if="item.note">{{ item.note }}</small>
    </article>
  </div>
</template>
