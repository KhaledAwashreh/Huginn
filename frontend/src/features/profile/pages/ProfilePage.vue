<script setup lang="ts">
import { computed, inject, ref, watch } from 'vue';
import { matchedRouteKey, onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router';
import Button from 'primevue/button';
import { ApiError } from '../../../api/apiError';
import PageHeader from '../../../shared/ui/PageHeader.vue';
import LoadingState from '../../../shared/ui/LoadingState.vue';
import ActionFeedback from '../../../shared/ui/ActionFeedback.vue';
import ErrorState from '../../../shared/ui/ErrorState.vue';
import { useBusinessSetup } from '../composables/useBusinessSetup';
import EditableSection from '../components/EditableSection.vue';
import ProfileBusinessCard from '../components/ProfileBusinessCard.vue';
import ProfileServices from '../components/ProfileServices.vue';
import ProfileIdealClients from '../components/ProfileIdealClients.vue';
import BusinessCardDialog from '../components/BusinessCardDialog.vue';
import MatchingSetupDialog from '../components/MatchingSetupDialog.vue';
import type { MatchingSection } from '../forms/matchingSetupDraft';

defineProps<{ googleOutcome?: 'linked' | 'failed' }>();

type Editing = 'card' | MatchingSection;
const savedMessage: Record<Editing, string> = {
  card: 'Business card saved.',
  services: 'Services saved.',
  icp: 'Ideal clients saved.',
};

const { profile, identity } = useBusinessSetup();
const editing = ref<Editing | null>(null);
const dialog = ref<{ canClose: () => Promise<boolean> } | null>(null);
const notice = ref('');
const conflict = computed(
  () => profile.error.value instanceof ApiError && profile.error.value.status === 409,
);

watch(
  identity,
  () => {
    editing.value = null;
    notice.value = '';
  },
  { flush: 'sync' },
);

function edit(section: Editing) {
  notice.value = '';
  editing.value = section;
}
function saved() {
  if (editing.value) notice.value = savedMessage[editing.value];
  editing.value = null;
}
async function canLeave() {
  return dialog.value ? dialog.value.canClose() : true;
}
if (inject(matchedRouteKey, null)) {
  onBeforeRouteLeave(canLeave);
  onBeforeRouteUpdate(canLeave);
}
</script>

<template>
  <div class="profile-page">
    <PageHeader title="Profile" />
    <ActionFeedback
      v-if="googleOutcome"
      :success="googleOutcome === 'linked' ? 'Google connected.' : ''"
      :error="
        googleOutcome === 'failed' ? 'Google could not be connected. Try again in Security.' : ''
      "
    />
    <LoadingState
      v-if="profile.isPending.value && !profile.data.value"
      message="Loading your profile…"
    />
    <ErrorState
      v-else-if="profile.isError.value && !profile.data.value"
      :message="
        conflict
          ? (profile.error.value as ApiError).message +
            ' Contact support to resolve multiple saved setup records.'
          : 'Your profile could not be loaded.'
      "
    >
      <Button
        v-if="!conflict"
        label="Retry profile"
        :disabled="profile.isFetching.value"
        @click="profile.refetch()"
      />
    </ErrorState>
    <template v-else-if="profile.data.value">
      <ErrorState v-if="profile.isError.value" message="Your profile could not be refreshed.">
        <Button
          label="Retry profile"
          :disabled="profile.isFetching.value"
          @click="profile.refetch()"
        />
      </ErrorState>
      <ActionFeedback :success="notice" />
      <EditableSection
        class="profile-card"
        label="Business card"
        edit-label="Edit business card"
        @edit="edit('card')"
      >
        <ProfileBusinessCard :setup="profile.data.value" />
      </EditableSection>
      <EditableSection label="Services" edit-label="Edit services" @edit="edit('services')">
        <ProfileServices :description="profile.data.value.service_offering?.description ?? null" />
      </EditableSection>
      <EditableSection label="Ideal clients" edit-label="Edit ideal clients" @edit="edit('icp')">
        <ProfileIdealClients :icp="profile.data.value.ideal_client_profile" />
      </EditableSection>
      <BusinessCardDialog
        v-if="editing === 'card'"
        ref="dialog"
        :saved="profile.data.value"
        @close="editing = null"
        @saved="saved"
      />
      <MatchingSetupDialog
        v-else-if="editing"
        ref="dialog"
        :saved="profile.data.value"
        :section="editing"
        @close="editing = null"
        @saved="saved"
      />
    </template>
  </div>
</template>

<style scoped>
.profile-page {
  width: min(100%, 50rem);
  display: grid;
  gap: var(--space-4);
  margin: 0 auto;
}
.profile-card {
  /* Extra height keeps the top-right Edit chip clear of the centred avatar. */
  padding-block: calc(var(--space-8) + var(--space-4));
  border-color: var(--color-border);
  background: var(--color-surface);
}
.profile-card:hover {
  background: var(--color-surface-muted);
}
</style>
