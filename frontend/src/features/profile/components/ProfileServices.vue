<script setup lang="ts">
defineProps<{ description: string | null }>();
</script>

<template>
  <h2>Services</h2>
  <p v-if="description" class="services-text">{{ description }}</p>
  <p v-else class="placeholder">
    Describe what you do, the services you sell and the problems you solve.
  </p>
</template>

<style scoped>
h2 {
  margin: 0 0 var(--space-3);
  font-size: 1.1875rem;
  line-height: 1.4;
}
p {
  margin: 0;
  overflow-wrap: anywhere;
}
.services-text {
  white-space: pre-line;
  line-height: 1.65;
}
.placeholder {
  color: var(--color-text-muted);
  font-style: italic;
}
</style>
