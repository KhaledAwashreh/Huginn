<script setup lang="ts">
import { ref } from 'vue';
import Button from 'primevue/button';
import FieldFeedback from '../../../../shared/ui/FieldFeedback.vue';
import { requestGoogleLink } from '../../../session/api/googleSignIn';
import { useGoogleSignIn } from '../../../session/composables/useGoogleSignIn';

const props = defineProps<{ canStart: () => boolean }>();
const google = useGoogleSignIn();
const pending = ref(false);
const error = ref('');

defineExpose({ canClose: () => !pending.value });

async function connectGoogle(): Promise<void> {
  if (pending.value || !props.canStart()) return;
  pending.value = true;
  error.value = '';
  try {
    const { authorization_url: authorizationUrl } = await requestGoogleLink();
    window.location.assign(authorizationUrl);
  } catch {
    error.value = 'Google could not be opened. Try again.';
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section
    v-if="google.data.value?.enabled"
    class="security"
    aria-labelledby="google-sign-in-title"
  >
    <h2 id="google-sign-in-title">Google sign-in</h2>
    <p v-if="google.data.value.linked">Google is connected to your account.</p>
    <Button
      v-else
      type="button"
      label="Connect Google"
      severity="secondary"
      :loading="pending"
      :disabled="pending"
      @click="connectGoogle"
    />
    <FieldFeedback :message="error" />
  </section>
</template>

<style scoped>
.security {
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-card);
  background: var(--color-surface);
}
h2 {
  margin-top: 0;
}
</style>
