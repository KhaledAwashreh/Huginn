import { computed, readonly, ref, type ComputedRef, type Ref } from 'vue';
import { COLOR_MODE_SWITCH_AVAILABLE } from '../availability/colorModeSwitch';

// Light/dark mode for the Studio theme: the `dark` class on <html> (ADR-0020).
export type ColorMode = 'light' | 'dark';

const STORAGE_KEY = 'huginn.color-mode';

export interface ColorModeEnvironment {
  available: boolean;
  readStored(): string | null;
  writeStored(mode: ColorMode): void;
  prefersDark(): boolean;
  apply(mode: ColorMode): void;
}

export interface ColorModeControl {
  available: boolean;
  mode: Readonly<Ref<ColorMode>>;
  label: ComputedRef<string>;
  start(): void;
  toggle(): void;
}

export function resolveColorMode(stored: string | null, prefersDark: boolean): ColorMode {
  if (stored === 'light' || stored === 'dark') return stored;
  return prefersDark ? 'dark' : 'light';
}

export function nextColorMode(mode: ColorMode): ColorMode {
  return mode === 'light' ? 'dark' : 'light';
}

export function colorModeSwitchLabel(mode: ColorMode): string {
  return nextColorMode(mode) === 'dark' ? 'Dark mode' : 'Light mode';
}

export function createColorMode(env: ColorModeEnvironment): ColorModeControl {
  const mode = ref<ColorMode>('light');

  function set(next: ColorMode): void {
    mode.value = next;
    env.apply(next);
  }

  return {
    available: env.available,
    mode: readonly(mode),
    label: computed(() => colorModeSwitchLabel(mode.value)),
    start() {
      if (env.available) set(resolveColorMode(env.readStored(), env.prefersDark()));
    },
    toggle() {
      if (!env.available) return;
      const next = nextColorMode(mode.value);
      env.writeStored(next);
      set(next);
    },
  };
}

const browserEnvironment: ColorModeEnvironment = {
  available: COLOR_MODE_SWITCH_AVAILABLE,
  readStored() {
    try {
      return window.localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  },
  writeStored(mode) {
    try {
      window.localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // The choice still applies for this visit.
    }
  },
  prefersDark() {
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
  },
  apply(mode) {
    document.documentElement.classList.toggle('dark', mode === 'dark');
  },
};

const appColorMode = createColorMode(browserEnvironment);

export function useColorMode(): ColorModeControl {
  return appColorMode;
}
