<script setup>
defineProps({
  placeholders: {
    type: Array,
    required: true
  }
});
</script>

<template>
  <div class="filter-bar">
    <input
      v-for="text in placeholders"
      :key="text"
      class="input"
      :value="text"
      readonly
    />
    <button class="primary-button">查询</button>
  </div>
</template>
