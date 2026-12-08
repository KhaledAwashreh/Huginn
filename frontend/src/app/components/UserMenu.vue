<script setup lang="ts">
import { computed, ref, useId } from 'vue';
import { useRouter } from 'vue-router';
import Menu, { type MenuPassThroughMethodOptions } from 'primevue/menu';
import { LogOut, Moon, Settings, Sun, UserRound } from '@lucide/vue';
import { ApiError } from '../../api/apiError';
import { useAccount } from '../../features/configuration/account/composables/useAccount';
import { useSession } from '../../features/session/composables/useSession';
import type { SettingsSection } from '../../shared/navigation/settingsSections';
import { workspaceLandingPath } from '../../shared/navigation/workspaceLanding';
import { initials } from '../../shared/lib/initials';
import { useColorMode } from '../../shared/theme/colorMode';

const emit = defineEmits<{ open: [section: SettingsSection] }>();
const session = useSession();
const router = useRouter();
const { account } = useAccount();
const menu = ref<InstanceType<typeof Menu> | null>(null);
const menuId = useId();
const expanded = ref(false);
const signingOut = ref(false);
const message = ref('');
const colorMode = useColorMode();

const nameParts = computed(() => {
  const data = account.data.value;
  return data ? [data.first_name.trim(), data.last_name.trim()].filter(Boolean) : [];
});
const name = computed(() => nameParts.value.join(' ') || 'Your account');
const avatarInitials = computed(() => initials(nameParts.value));
const email = computed(() => account.data.value?.email ?? '');

// Settings is the one entry point; Admin is a section inside it (DESIGN.md, Navigation).
const items = computed(() => [
  { label: 'Settings', lucide: Settings, command: () => emit('open', 'account') },
  {
    label: colorMode.label.value,
    lucide: colorMode.mode.value === 'dark' ? Sun : Moon,
    disabled: !colorMode.available,
    hint: colorMode.available ? undefined : 'Coming soon',
    command: () => colorMode.toggle(),
  },
  { separator: true },
  { label: 'Sign out', lucide: LogOut, command: () => void signOut() },
]);

// PrimeVue names the menuitem from its label only; announce the hint too.
// context.item is the raw model item (primevue/menu Menuitem.getPTOptions).
function itemPassThrough({ context }: MenuPassThroughMethodOptions) {
  const hint: unknown = context.item?.hint;
  return typeof hint === 'string' ? { 'aria-description': hint } : {};
}

async function signOut(): Promise<void> {
  if (signingOut.value) return;
  signingOut.value = true;
  message.value = '';
  try {
    // Ask the active editor's existing route guard before sending logout or
    // clearing the session. Keep the shell mounted so logout errors stay visible.
    try {
      await router.push(workspaceLandingPath);
    } catch {
      message.value = 'Could not leave this page. Your draft is still here.';
      return;
    }
    if (router.currentRoute.value.path !== workspaceLandingPath) return;

    await session.logout();
    await router.replace('/login');
  } catch (error) {
    message.value = error instanceof ApiError ? error.message : 'Sign out failed. Try again.';
  } finally {
    signingOut.value = false;
  }
}
</script>

<template>
  <div class="user-menu">
    <button
      type="button"
      class="user-menu-trigger"
      aria-haspopup="true"
      :aria-controls="menuId"
      :aria-expanded="expanded"
      @click="menu?.toggle($event)"
    >
      <span class="avatar" aria-hidden="true">
        <template v-if="avatarInitials">{{ avatarInitials }}</template>
        <UserRound v-else :size="18" />
      </span>
      <span class="visually-hidden">{{ name }}</span>
    </button>
    <Menu
      :id="menuId"
      ref="menu"
      :model="items"
      popup
      append-to="self"
      class="user-menu-popup"
      :pt="{ item: itemPassThrough }"
      @show="expanded = true"
      @hide="expanded = false"
    >
      <template #start>
        <div class="identity">
          <span class="avatar" aria-hidden="true">
            <template v-if="avatarInitials">{{ avatarInitials }}</template>
            <UserRound v-else :size="18" />
          </span>
          <span class="identity-text">
            <span class="identity-name">{{ name }}</span>
            <span v-if="email" class="identity-email">{{ email }}</span>
          </span>
        </div>
      </template>
      <template #item="{ item, props }">
        <a v-bind="props.action" class="user-menu-item">
          <component :is="item.lucide" :size="18" :stroke-width="1.75" aria-hidden="true" />
          <span>{{ item.label }}</span>
          <span v-if="item.hint" class="user-menu-hint">{{ item.hint }}</span>
        </a>
      </template>
    </Menu>
    <p v-if="message" class="user-menu-error" role="alert">{{ message }}</p>
  </div>
</template>

<style scoped>
.user-menu {
  position: relative;
}
.user-menu-trigger {
  display: block;
  padding: 2px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
}
.avatar {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: var(--color-border);
  color: var(--color-text);
  font-size: 13px;
  font-weight: 600;
}
.user-menu-trigger:hover .avatar,
.user-menu-trigger[aria-expanded='true'] .avatar {
  background: var(--color-text-muted);
  color: var(--color-surface);
}
.identity {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3);
  border-bottom: 1px solid var(--color-border);
}
.identity .avatar {
  flex: none;
}
.identity-text {
  display: grid;
  min-width: 0;
}
.identity-name {
  font-weight: 600;
}
.identity-email {
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 0.875rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.user-menu-item {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}
.user-menu-item svg {
  color: var(--color-text-muted);
}
.user-menu-hint {
  margin-left: auto;
  color: var(--color-text-muted);
  font-size: 0.875rem;
}
.user-menu-error {
  position: absolute;
  top: calc(100% + var(--space-1));
  right: 0;
  width: 14rem;
  margin: 0;
  color: var(--color-danger-text);
  font-size: 14px;
}
</style>

<style>
/* Anchored under the avatar; PrimeVue's computed position assumes a body-level overlay. */
.user-menu .user-menu-popup {
  top: calc(100% + var(--space-1)) !important;
  right: 0 !important;
  left: auto !important;
  inset-inline-start: auto !important;
  margin-top: 0 !important;
  width: 16rem;
}
</style>
