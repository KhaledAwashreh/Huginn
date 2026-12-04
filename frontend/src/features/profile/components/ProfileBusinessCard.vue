<script setup lang="ts">
import { computed } from 'vue';
import { initials } from '../../../shared/lib/initials';
import type { BusinessSetup } from '../models/businessSetup';

const props = defineProps<{ setup: BusinessSetup }>();
const name = computed(() =>
  [props.setup.user.first_name, props.setup.user.last_name].join(' ').trim(),
);
const avatar = computed(() => initials([props.setup.user.first_name, props.setup.user.last_name]));
</script>

<template>
  <div class="business-card">
    <div class="business-card__identity">
      <h2>{{ name }}</h2>
      <p v-if="setup.business.tagline" class="business-card__tagline">
        {{ setup.business.tagline }}
      </p>
      <p v-else class="business-card__tagline placeholder">
        Add a title or tagline that says what you do.
      </p>
    </div>
    <span class="profile-avatar" aria-hidden="true">{{ avatar }}</span>
    <div class="business-card__footer">
      <p class="business-card__business">
        <span v-if="setup.business.name" class="business-card__business-name">{{
          setup.business.name
        }}</span>
        <span v-else class="placeholder">Add your business name</span>
        <template v-if="setup.business.location">
          <span class="business-card__separator" aria-hidden="true">·</span>
          <span>{{ setup.business.location }}</span>
        </template>
      </p>
    </div>
  </div>
</template>

<style scoped>
.business-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: var(--space-6) var(--space-6);
  align-items: center;
}
.business-card__identity {
  display: grid;
  gap: var(--space-2);
  min-width: 0;
}
h2,
p {
  margin: 0;
  overflow-wrap: anywhere;
}
h2 {
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.01em;
}
.business-card__tagline {
  max-width: 32rem;
  color: var(--color-text-muted);
  font-size: 1.125rem;
  line-height: 1.4;
}
.profile-avatar {
  /* Spans both rows so it sits centred between the card's top and bottom edges. */
  grid-column: 2;
  grid-row: 1 / span 2;
  display: grid;
  place-items: center;
  width: 6rem;
  height: 6rem;
  border-radius: 50%;
  background: var(--color-primary);
  color: #fff;
  font-size: 2rem;
  font-weight: 650;
}
.business-card__footer {
  grid-column: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-4);
  color: var(--color-text-muted);
  font-size: 0.875rem;
}
.business-card__business {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.business-card__business-name {
  color: var(--color-text);
  font-weight: 600;
}
.placeholder {
  color: var(--color-text-muted);
  font-style: italic;
  font-weight: 400;
}
@media (max-width: 600px) {
  h2 {
    font-size: 1.5rem;
  }
  .business-card__tagline {
    font-size: 1rem;
  }
  .profile-avatar {
    width: 4rem;
    height: 4rem;
    font-size: 1.25rem;
  }
}
</style>
