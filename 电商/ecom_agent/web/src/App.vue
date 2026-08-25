<script setup lang="ts">
import { onMounted } from "vue";

import AppShell from "@/components/AppShell.vue";
import { useConsoleData } from "@/composables/useConsoleData";

const { loadError, refresh } = useConsoleData();

onMounted(refresh);
</script>

<template>
  <AppShell>
    <p v-if="loadError" class="inline-error" role="alert">{{ loadError }}</p>
    <RouterView />
  </AppShell>
</template>
