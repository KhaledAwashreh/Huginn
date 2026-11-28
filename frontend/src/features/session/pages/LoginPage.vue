<script setup lang="ts">
import { reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import Button from 'primevue/button';
import InputText from 'primevue/inputtext';
import Password from 'primevue/password';
import { ApiError } from '../../../api/apiError';
import FieldFeedback from '../../../shared/ui/FieldFeedback.vue';
import { validateReturnPath } from '../../../shared/navigation/validateReturnPath';
import { googleSignInStartPath } from '../api/googleSignIn';
// Official asset from https://developers.google.com/identity/branding-guidelines.
import googleSignInImage from '../assets/google-sign-in.png';
import { useGoogleSignIn } from '../composables/useGoogleSignIn';
import { useSession } from '../composables/useSession';

const router = useRouter();
const route = useRoute();
const session = useSession();
const google = useGoogleSignIn();
function googleStartUrl(): string {
  const returnPath = validateReturnPath(route.query.return);
  return returnPath === '/'
    ? googleSignInStartPath
    : `${googleSignInStartPath}?${new URLSearchParams({ return: returnPath })}`;
}
const draft = reactive({ email: '', password: '' });
const pending = ref(false);
const message = ref(
  route.query.google === 'failed'
    ? 'Google sign-in could not be completed. Sign in with your email and password.'
    : '',
);
async function submit(): Promise<void> {
  if (pending.value) return;
  pending.value = true;
  message.value = '';
  try {
    await session.login({ email: draft.email.trim(), password: draft.password });
    await router.replace(validateReturnPath(route.query.return));
  } catch (error) {
    message.value =
      error instanceof ApiError
        ? error.status === 401
          ? 'Unable to sign in. Check your email and password. If you just created an account, verify your email first.'
          : error.message
        : 'Sign in could not be completed. Check your connection and try again.';
  } finally {
    draft.password = '';
    pending.value = false;
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card" aria-labelledby="login-title">
      <p class="brand">Huginn</p>
      <h1 id="login-title" tabindex="-1">Welcome back</h1>
      <p class="muted">Sign in to your workspace.</p>
      <form class="form-stack" @submit.prevent="submit">
        <div class="field-group">
          <label for="login-email">Email</label>
          <InputText
            id="login-email"
            v-model="draft.email"
            type="email"
            autocomplete="username"
            required
            :disabled="pending"
          />
        </div>
        <div class="field-group">
          <label for="login-password">Password</label>
          <Password
            v-model="draft.password"
            input-id="login-password"
            :feedback="false"
            :disabled="pending"
            :input-props="{
              autocomplete: 'current-password',
              'aria-expanded': undefined,
              'aria-haspopup': undefined,
              required: true,
              'aria-describedby': message ? 'login-error' : undefined,
            }"
          />
        </div>
        <FieldFeedback id="login-error" :message="message" />
        <Button type="submit" label="Sign in" :loading="pending" :disabled="pending" />
      </form>
      <a v-if="google.data.value?.enabled" :href="googleStartUrl()" class="google-sign-in">
        <img :src="googleSignInImage" alt="Sign in with Google" width="180" height="40" />
      </a>
      <p><RouterLink to="/create-account">Create account</RouterLink></p>
      <p><RouterLink to="/forgot-password">Forgot password</RouterLink></p>
    </section>
  </main>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: var(--space-6);
}
.auth-card {
  width: min(100%, 400px);
  padding: var(--space-8);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-card);
  background: var(--color-surface);
}
.brand {
  margin: 0 0 var(--space-6);
  color: var(--color-primary);
  font-weight: 700;
  letter-spacing: -0.02em;
}
h1 {
  font-size: 24px;
  line-height: 1.25;
  margin: 0;
}
.muted {
  color: var(--color-text-muted);
  margin: var(--space-2) 0 var(--space-6);
}
.form-stack,
.field-group {
  display: grid;
  gap: var(--space-2);
}
.form-stack {
  gap: var(--space-5);
}
.field-group label {
  font-weight: 600;
}
.google-sign-in {
  display: inline-block;
  max-width: 100%;
  margin-top: var(--space-3);
}
.google-sign-in img {
  display: block;
  max-width: 100%;
  height: auto;
}
:deep(.p-password),
:deep(.p-password-input) {
  width: 100%;
}
@media (max-width: 400px) {
  .auth-page {
    padding: var(--space-4);
  }
  .auth-card {
    padding: var(--space-5);
  }
}
</style>
