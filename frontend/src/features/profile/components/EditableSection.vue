<script setup lang="ts">
import { Pencil } from '@lucide/vue';

// Profile sections read as text; the whole section opens its own edit dialog (DESIGN.md, Profile).
defineProps<{ label: string; editLabel: string }>();
defineEmits<{ edit: [] }>();
</script>

<template>
  <section class="editable-section" :aria-label="label">
    <slot />
    <button
      type="button"
      class="editable-section__edit"
      :aria-label="editLabel"
      @click="$emit('edit')"
    >
      <span class="editable-section__chip" aria-hidden="true"><Pencil :size="14" />Edit</span>
    </button>
  </section>
</template>

<style scoped>
.editable-section {
  position: relative;
  padding: var(--space-6);
  border: 1px solid transparent;
  border-radius: var(--radius-card);
  transition:
    background-color 120ms ease,
    border-color 120ms ease;
}
.editable-section:hover {
  border-color: var(--color-border);
  background: var(--color-surface-muted);
}
.editable-section:has(.editable-section__edit:focus-visible) {
  border-color: var(--color-primary);
  box-shadow: var(--focus-ring);
}
/* The button overlays the whole section, so a click anywhere on it opens the dialog. */
.editable-section__edit {
  position: absolute;
  inset: 0;
  padding: 0;
  border: 0;
  border-radius: inherit;
  background: transparent;
  font: inherit;
  cursor: pointer;
}
.editable-section__edit:focus-visible {
  outline: none;
}
.editable-section__chip {
  position: absolute;
  top: var(--space-4);
  right: var(--space-4);
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding: var(--space-1) var(--space-2);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-control);
  background: var(--color-surface);
  color: var(--color-text);
  font-size: 0.875rem;
  opacity: 0;
  transition: opacity 120ms ease;
}
.editable-section:hover .editable-section__chip,
.editable-section__edit:focus-visible .editable-section__chip {
  opacity: 1;
}
@media (hover: none) {
  .editable-section__chip {
    opacity: 1;
  }
}
@media (prefers-reduced-motion: reduce) {
  .editable-section,
  .editable-section__chip {
    transition: none;
  }
}
</style>
