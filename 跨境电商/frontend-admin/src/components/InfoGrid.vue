<script setup>
defineProps({
  items: {
    type: Array,
    required: true
  }
});
</script>

<template>
  <div class="card-grid two-col">
    <article v-for="item in items" :key="item.title" class="info-card">
      <h4>{{ item.title }}</h4>
      <p>{{ item.text }}</p>
    </article>
  </div>
</template>
