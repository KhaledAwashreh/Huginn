<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import InputText from 'primevue/inputtext';
import Textarea from 'primevue/textarea';
import { ApiError } from '../../../api/apiError';
import FieldFeedback from '../../../shared/ui/FieldFeedback.vue';
import ActionFeedback from '../../../shared/ui/ActionFeedback.vue';
import { useDirtyDraft } from '../../../shared/forms/useDirtyDraft';
import IdealClientProfileFields from '../../configuration/ideal-client-profiles/components/IdealClientProfileFields.vue';
import { icpSelectionConflicts } from '../../configuration/ideal-client-profiles/forms/icpSelectionConflicts';
import { useBusinessSetup } from '../composables/useBusinessSetup';
import {
  matchingSetupDraft,
  matchingSetupRequest,
  type MatchingSection,
} from '../forms/matchingSetupDraft';
import type { BusinessSetup } from '../models/businessSetup';

// Services, ICP targets and exclusions are three steps over one draft and one setup PUT
// (DESIGN.md, Profile).
const props = defineProps<{ saved: BusinessSetup; section: MatchingSection }>();
const emit = defineEmits<{ close: []; saved: [] }>();
type Step = 'services' | 'icp' | 'exclusions';
const steps = [
  { id: 'services', label: 'Services' },
  { id: 'icp', label: 'Clients' },
  { id: 'exclusions', label: 'Exclusions' },
] as const satisfies readonly { id: Step; label: string }[];
const { save } = useBusinessSetup();
const { draft, rebase, canLeave } = useDirtyDraft(matchingSetupDraft(props.saved));
watch(
  () => props.saved,
  (next) => rebase(matchingSetupDraft(next)),
);
const step = ref<Step>(props.section);
const stepIndex = computed(() => steps.findIndex((item) => item.id === step.value));
const nextStep = computed(() => steps[stepIndex.value + 1]?.id);
const previousStep = computed(() => steps[stepIndex.value - 1]?.id);
const stepHeading = ref<HTMLElement | null>(null);
// Never hide a name that Save would still reject, and once shown, keep it while being edited.
const showBusinessName = ref(false);
watch(
  () => !props.saved.business.name || !draft.value.business_name.trim(),
  (needed) => {
    if (needed) showBusinessName.value = true;
  },
  { immediate: true },
);
const complete = computed(
  () =>
    Boolean(props.saved.business.name) &&
    Boolean(props.saved.service_offering) &&
    Boolean(props.saved.ideal_client_profile),
);
// Until setup is complete each step leads on, so Save waits for the last step.
const canSaveHere = computed(() => !nextStep.value || complete.value);
const header = computed(() => (complete.value ? 'Services and ideal clients' : 'Set up matching'));
const pending = computed(() => save.isPending.value);
const error = ref('');
const validation = ref<ApiError | null>(null);
const serviceError = ref('');
const businessNameError = ref('');
const icpConflicts = computed(() => icpSelectionConflicts(draft.value.ideal_client_profile));
const icpValidation = computed(() =>
  validation.value
    ? new ApiError(
        validation.value.status,
        validation.value.code,
        validation.value.message,
        validation.value.fields
          .filter((item) => item.path[0] === 'ideal_client_profile')
          .map((item) => ({ ...item, path: item.path.slice(1) })),
      )
    : null,
);

async function goTo(next: Step) {
  step.value = next;
  await nextTick();
  stepHeading.value?.focus();
}

async function canClose(): Promise<boolean> {
  return !pending.value && (await canLeave());
}
async function close() {
  if (await canClose()) emit('close');
}
defineExpose({ canClose });

function checkServicesStep(): boolean {
  serviceError.value = businessNameError.value = '';
  if (!draft.value.business_name.trim()) businessNameError.value = 'Enter your business name.';
  if (!draft.value.service_description.trim())
    serviceError.value = 'Describe the services you sell.';
  return !businessNameError.value && !serviceError.value;
}

async function submit() {
  if (pending.value) return;
  error.value = '';
  if (!canSaveHere.value) {
    const ready = step.value === 'services' ? checkServicesStep() : true;
    if (ready && nextStep.value) await goTo(nextStep.value);
    return;
  }
  validation.value = null;
  if (!checkServicesStep()) return goTo('services');
  if (icpConflicts.value.length) return;
  try {
    await save.mutateAsync(matchingSetupRequest(props.saved, draft.value));
    emit('saved');
  } catch (failure) {
    if (failure instanceof ApiError && failure.status < 500) {
      validation.value = failure;
      error.value = failure.message;
      serviceError.value =
        failure.fields.find((item) => item.path[0] === 'service_description')?.message ?? '';
      businessNameError.value =
        failure.fields.find((item) => item.path[0] === 'business_name')?.message ?? '';
      if (serviceError.value || businessNameError.value) await goTo('services');
      else if (icpValidation.value?.fields.some((item) => item.path[0] === 'exclusions'))
        await goTo('exclusions');
      else if (icpValidation.value?.fields.length) await goTo('icp');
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
    :header="header"
    class="matching-dialog"
    :style="{ width: 'min(46rem, calc(100vw - 2rem))', height: 'min(38rem, calc(100vh - 2rem))' }"
    :pt="{ content: { class: 'matching-dialog__content' } }"
    @update:visible="(next: boolean) => !next && close()"
    @keydown.esc="(event: KeyboardEvent) => !event.defaultPrevented && close()"
  >
    <!-- Escape anywhere in the dialog takes the guarded close. PrimeVue selects mark every
         Escape handled, so Escape on a select is left to it. -->
    <form class="profile-dialog-form" novalidate @submit.prevent="submit">
      <nav aria-label="Steps">
        <ol class="steps">
          <li v-for="(item, index) in steps" :key="item.id">
            <button
              type="button"
              class="step"
              :aria-current="step === item.id ? 'step' : undefined"
              :disabled="pending"
              @click="goTo(item.id)"
            >
              <span class="step__number" aria-hidden="true">{{ index + 1 }}</span>
              <span class="visually-hidden">Step {{ index + 1 }} of {{ steps.length }}:</span>
              {{ item.label }}
            </button>
          </li>
        </ol>
      </nav>
      <div class="step-body">
        <template v-if="step === 'services'">
          <div class="step-intro">
            <h3 id="services-step-heading" ref="stepHeading" tabindex="-1">Services</h3>
            <p id="service-description-help">
              What you do, the services you sell and the problems you solve.
            </p>
          </div>
          <div v-if="showBusinessName" class="field">
            <label for="setup-business-name">Business name</label>
            <InputText
              id="setup-business-name"
              v-model="draft.business_name"
              autocomplete="organization"
              :disabled="pending"
              :aria-invalid="Boolean(businessNameError)"
              :aria-describedby="businessNameError ? 'setup-business-name-error' : undefined"
            />
            <FieldFeedback id="setup-business-name-error" :message="businessNameError" />
          </div>
          <div class="field">
            <label for="service-description" class="visually-hidden">Services</label>
            <Textarea
              id="service-description"
              v-model="draft.service_description"
              rows="8"
              :disabled="pending"
              :aria-invalid="Boolean(serviceError)"
              :aria-describedby="
                serviceError
                  ? 'service-description-help service-description-error'
                  : 'service-description-help'
              "
            />
            <FieldFeedback id="service-description-error" :message="serviceError" />
          </div>
        </template>
        <template v-else>
          <div class="step-intro">
            <h3 ref="stepHeading" tabindex="-1">
              {{ step === 'icp' ? 'Clients' : 'Exclusions' }}
            </h3>
            <p v-if="step === 'icp'">
              Your ideal client profile: the kinds of companies you want to work with.
            </p>
            <p v-else>Industries, countries and companies you're not interested in working with.</p>
          </div>
          <IdealClientProfileFields
            v-model="draft.ideal_client_profile"
            compact
            :part="step === 'icp' ? 'targets' : 'exclusions'"
            :disabled="pending"
            :validation="icpValidation"
          />
        </template>
        <!-- Outside the steps: a refresh can add a conflict while Services is showing. -->
        <p v-for="conflict in icpConflicts" :key="conflict" class="field-error" role="alert">
          {{ conflict }}
        </p>
      </div>
      <ActionFeedback :error="error" />
      <div class="profile-dialog-actions">
        <Button
          class="profile-dialog-cancel"
          type="button"
          label="Cancel"
          aria-label="Cancel"
          severity="secondary"
          :disabled="pending"
          @click="close"
        />
        <Button
          v-if="previousStep"
          type="button"
          label="Back"
          aria-label="Back"
          severity="secondary"
          :disabled="pending"
          @click="goTo(previousStep)"
        />
        <Button
          v-if="nextStep && canSaveHere"
          type="button"
          label="Next"
          aria-label="Next"
          severity="secondary"
          :disabled="pending"
          @click="goTo(nextStep)"
        />
        <Button v-else-if="nextStep" type="submit" label="Next" aria-label="Next" />
        <Button
          v-if="canSaveHere"
          type="submit"
          :label="pending ? 'Saving…' : 'Save'"
          aria-label="Save"
          :loading="pending"
          :disabled="pending || icpConflicts.length > 0"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
/* Fixed dialog size: the form fills it, the step body scrolls, actions stay at the bottom. */
:global(.matching-dialog__content) {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}
.profile-dialog-form {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--space-5);
  min-height: 0;
}
.step-body {
  display: grid;
  align-content: start;
  gap: var(--space-5);
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 2px;
}
.steps {
  display: flex;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}
.step {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-1) var(--space-3) var(--space-1) var(--space-1);
  border: 1px solid var(--color-border);
  border-radius: 999px;
  background: var(--color-surface);
  color: var(--color-text-muted);
  font: inherit;
  font-size: 0.875rem;
  cursor: pointer;
}
.step[aria-current='step'] {
  border-color: var(--color-primary);
  color: var(--color-text);
  font-weight: 600;
}
.step:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
}
.step__number {
  display: grid;
  place-items: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  background: var(--color-surface-muted);
}
.step[aria-current='step'] .step__number {
  background: var(--color-primary);
  color: #fff;
}
.step-intro {
  display: grid;
  gap: var(--space-1);
}
.step-intro p {
  margin: 0;
  color: var(--color-text-muted);
}
h3 {
  margin: 0;
  font-size: 1.125rem;
}
h3:focus {
  outline: none;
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
.field :deep(input),
.field :deep(textarea) {
  width: 100%;
}
.field :deep(textarea) {
  width: 100%;
  resize: vertical;
  line-height: 1.65;
}
.field-error {
  margin: 0;
  color: var(--color-danger-text);
}
.profile-dialog-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
}
.profile-dialog-actions :deep(.profile-dialog-cancel) {
  margin-right: auto;
}
</style>
