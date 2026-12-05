<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import InputText from 'primevue/inputtext';
import { ApiError } from '../../../api/apiError';
import FieldFeedback from '../../../shared/ui/FieldFeedback.vue';
import ActionFeedback from '../../../shared/ui/ActionFeedback.vue';
import { useDirtyDraft } from '../../../shared/forms/useDirtyDraft';
import { useBusinessSetup } from '../composables/useBusinessSetup';
import { useBusinessCardSave } from '../composables/useBusinessCardSave';
import {
  businessCardChanges,
  businessCardDraft,
  missingBusinessCardFields,
  type BusinessCardDraft,
} from '../forms/businessCardDraft';
import type { BusinessSetup } from '../models/businessSetup';

const props = defineProps<{ saved: BusinessSetup }>();
const emit = defineEmits<{ close: []; saved: [] }>();
const { identity } = useBusinessSetup();
const save = useBusinessCardSave(identity);
const { draft, rebase, canLeave } = useDirtyDraft(businessCardDraft(props.saved));
watch(
  () => props.saved,
  (next) => rebase(businessCardDraft(next)),
);
const pending = computed(() => save.isPending.value);
const error = ref('');
const fieldErrors = ref<Partial<Record<keyof BusinessCardDraft, string>>>({});
const required = {
  first_name: 'Enter your first name.',
  last_name: 'Enter your last name.',
  business_name: 'Enter your business name.',
};
// Server paths for the business record use its own field names.
const serverField: Record<string, keyof BusinessCardDraft> = {
  first_name: 'first_name',
  last_name: 'last_name',
  name: 'business_name',
  tagline: 'tagline',
  location: 'location',
};
const fields = [
  { key: 'first_name', id: 'card-first-name', label: 'First name', autocomplete: 'given-name' },
  { key: 'last_name', id: 'card-last-name', label: 'Last name', autocomplete: 'family-name' },
  {
    key: 'business_name',
    id: 'card-business-name',
    label: 'Business name',
    autocomplete: 'organization',
  },
  {
    key: 'tagline',
    id: 'card-tagline',
    label: 'Title or tagline',
    help: 'One line under your business name, for example "Fractional design leadership for B2B SaaS".',
  },
  { key: 'location', id: 'card-location', label: 'Location', help: 'City and country.' },
] as const;

async function canClose(): Promise<boolean> {
  return !pending.value && (await canLeave());
}
async function close() {
  if (await canClose()) emit('close');
}
defineExpose({ canClose });

async function submit() {
  if (pending.value) return;
  error.value = '';
  fieldErrors.value = Object.fromEntries(
    missingBusinessCardFields(draft.value).map((field) => [field, required[field]]),
  );
  if (Object.keys(fieldErrors.value).length) return;
  const changes = businessCardChanges(props.saved, draft.value);
  if (!changes.account && !changes.business) return emit('close');
  try {
    await save.mutateAsync(changes);
    emit('saved');
  } catch (failure) {
    if (failure instanceof ApiError && failure.status < 500) {
      error.value = failure.message;
      fieldErrors.value = Object.fromEntries(
        failure.fields.flatMap((item) => {
          const key = serverField[String(item.path[0])];
          return key ? [[key, item.message]] : [];
        }),
      );
    } else
      error.value =
        'The save could not be confirmed. Your changes are still here. Try saving again.';
  }
}
</script>

<template>
  <Dialog
    :visible="true"
    modal
    :draggable="false"
    :close-on-escape="false"
    header="Edit business card"
    :style="{ width: 'min(36rem, calc(100vw - 2rem))' }"
    @update:visible="(next: boolean) => !next && close()"
    @keydown.esc="(event: KeyboardEvent) => !event.defaultPrevented && close()"
  >
    <!-- Escape anywhere in the dialog, header included, takes the guarded close; a select
         that handles Escape marks it handled, so only an unhandled Escape closes. -->
    <form class="profile-dialog-form" novalidate @submit.prevent="submit">
      <div v-for="field in fields" :key="field.key" class="field">
        <label :for="field.id"
          >{{ field.label }}<span v-if="field.key in required"> (required)</span></label
        >
        <InputText
          :id="field.id"
          v-model="draft[field.key]"
          :autocomplete="'autocomplete' in field ? field.autocomplete : 'off'"
          :disabled="pending"
          :aria-invalid="Boolean(fieldErrors[field.key])"
          :aria-describedby="
            [
              'help' in field ? `${field.id}-help` : '',
              fieldErrors[field.key] ? `${field.id}-error` : '',
            ]
              .filter(Boolean)
              .join(' ') || undefined
          "
        />
        <small v-if="'help' in field" :id="`${field.id}-help`">{{ field.help }}</small>
        <FieldFeedback :id="`${field.id}-error`" :message="fieldErrors[field.key] ?? ''" />
      </div>
      <ActionFeedback :error="error" />
      <div class="profile-dialog-actions">
        <Button
          type="button"
          label="Cancel"
          aria-label="Cancel"
          severity="secondary"
          :disabled="pending"
          @click="close"
        />
        <Button
          type="submit"
          :label="pending ? 'Saving…' : 'Save'"
          :loading="pending"
          :disabled="pending"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.profile-dialog-form {
  display: grid;
  gap: var(--space-5);
}
.field {
  display: grid;
  gap: var(--space-2);
}
label {
  font-weight: 600;
  font-size: 0.875rem;
}
label span,
small {
  font-weight: 400;
  color: var(--color-text-muted);
}
.field :deep(input) {
  width: 100%;
}
.profile-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
</style>
