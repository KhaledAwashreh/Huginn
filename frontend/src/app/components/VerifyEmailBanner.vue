<script setup lang="ts">
import { computed } from 'vue';
import Button from 'primevue/button';
import { useAccountSecurity } from '../../features/account-lifecycle/composables/useAccountSecurity';

// Shown app-wide because verification gates weekly recommendations (DESIGN.md, Navigation).
defineEmits<{ openSecurity: [] }>();
const security = useAccountSecurity();
const needsVerification = computed(() => security.data.value?.email_verified === false);
</script>

<template>
  <div v-if="needsVerification" class="verify-banner" role="region" aria-label="Email verification">
    <div class="verify-banner__inner">
      <p>Verify your email in Security before your first weekly recommendations.</p>
      <Button
        label="Open Security"
        aria-label="Open Security"
        text
        size="small"
        @click="$emit('openSecurity')"
      />
    </div>
  </div>
</template>

<style scoped>
.verify-banner {
  border-bottom: 1px solid var(--color-warning-border);
  background: var(--color-warning-surface);
  color: var(--color-warning-text);
}
.verify-banner__inner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2) var(--space-3);
  width: min(100%, var(--content-max-width));
  margin: 0 auto;
  padding: var(--space-2) var(--space-6);
}
p {
  margin: 0;
}
@media (max-width: 899px) {
  .verify-banner__inner {
    padding-inline: var(--space-4);
  }
}
</style>
