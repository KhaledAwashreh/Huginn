<script setup lang="ts">
import { ref } from 'vue';
import PasswordSecurityForm from './PasswordSecurityForm.vue';
import GoogleSignInSettings from './GoogleSignInSettings.vue';
import RecoveryEmailEnrollment from '../../../account-lifecycle/components/RecoveryEmailEnrollment.vue';
const passwordForm = ref<InstanceType<typeof PasswordSecurityForm> | null>(null);
const emailForm = ref<InstanceType<typeof RecoveryEmailEnrollment> | null>(null);
const googleForm = ref<InstanceType<typeof GoogleSignInSettings> | null>(null);
function canClose(): boolean {
  return (
    (googleForm.value?.canClose() ?? true) &&
    (passwordForm.value?.canClose() ?? true) &&
    (emailForm.value?.canClose?.() ?? true)
  );
}
defineExpose({ canClose });
</script>
<template>
  <div class="account-security">
    <PasswordSecurityForm ref="passwordForm" />
    <RecoveryEmailEnrollment ref="emailForm" />
    <GoogleSignInSettings ref="googleForm" :can-start="canClose" />
  </div>
</template>
<style scoped>
.account-security {
  display: grid;
  gap: var(--space-8);
  max-width: 52rem;
}
</style>
