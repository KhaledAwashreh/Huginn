<script setup lang="ts">
import { computed } from 'vue';
import type { components } from '../../../api/generated/schema';
import { icpTagGroups } from '../lib/profileFormatting';

const props = defineProps<{ icp: components['schemas']['IdealClientProfileResponse'] | null }>();
const groups = computed(() => (props.icp ? icpTagGroups(props.icp) : []));
</script>

<template>
  <h2>Ideal clients</h2>
  <template v-if="icp">
    <dl v-if="groups.length" class="icp-groups">
      <div v-for="group in groups" :key="group.label" class="icp-group">
        <dt>{{ group.label }}</dt>
        <dd>
          <ul>
            <li
              v-for="tag in group.tags"
              :key="tag"
              :class="['icp-tag', { 'icp-tag--excluded': group.label === 'Excluding' }]"
            >
              {{ tag }}
            </li>
          </ul>
        </dd>
      </div>
    </dl>
    <p v-else class="placeholder">All industries, company sizes and locations.</p>
  </template>
  <p v-else class="placeholder">Add the companies you want to work with.</p>
</template>

<style scoped>
h2 {
  margin: 0 0 var(--space-3);
  font-size: 1.1875rem;
  line-height: 1.4;
}
p,
dl,
dd,
ul {
  margin: 0;
  padding: 0;
  overflow-wrap: anywhere;
}
.icp-groups {
  display: grid;
  gap: var(--space-3);
}
.icp-group {
  display: grid;
  grid-template-columns: 8rem minmax(0, 1fr);
  gap: var(--space-3);
  align-items: baseline;
}
dt {
  color: var(--color-text-muted);
  font-size: 0.875rem;
}
ul {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  list-style: none;
}
.icp-tag {
  padding: 2px var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: 999px;
  background: var(--color-surface);
  font-size: 0.875rem;
}
.icp-tag--excluded {
  border-style: dashed;
  color: var(--color-text-muted);
}
.placeholder {
  color: var(--color-text-muted);
  font-style: italic;
}
@media (max-width: 600px) {
  .icp-group {
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-1);
  }
}
</style>
