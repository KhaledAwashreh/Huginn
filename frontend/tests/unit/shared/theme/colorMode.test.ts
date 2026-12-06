import { expect, it, vi } from 'vitest';
import {
  colorModeSwitchLabel,
  createColorMode,
  nextColorMode,
  resolveColorMode,
  type ColorModeEnvironment,
} from '@/shared/theme/colorMode';

function environment(overrides: Partial<ColorModeEnvironment> = {}): ColorModeEnvironment {
  return {
    available: true,
    readStored: vi.fn(() => null),
    writeStored: vi.fn(),
    prefersDark: vi.fn(() => false),
    apply: vi.fn(),
    ...overrides,
  };
}

it('uses a stored choice first and falls back to the system preference', () => {
  expect(resolveColorMode('dark', false)).toBe('dark');
  expect(resolveColorMode('light', true)).toBe('light');
  expect(resolveColorMode(null, true)).toBe('dark');
  expect(resolveColorMode('sepia', false)).toBe('light');
});

it('names the mode the switch moves to', () => {
  expect(nextColorMode('light')).toBe('dark');
  expect(nextColorMode('dark')).toBe('light');
  expect(colorModeSwitchLabel('light')).toBe('Dark mode');
  expect(colorModeSwitchLabel('dark')).toBe('Light mode');
});

it('applies the resolved mode on start and remembers each switch', () => {
  const env = environment({ readStored: vi.fn(() => 'dark') });
  const colorMode = createColorMode(env);

  colorMode.start();
  expect(colorMode.mode.value).toBe('dark');
  expect(colorMode.label.value).toBe('Light mode');
  expect(env.apply).toHaveBeenLastCalledWith('dark');

  colorMode.toggle();
  expect(colorMode.mode.value).toBe('light');
  expect(env.writeStored).toHaveBeenCalledWith('light');
  expect(env.apply).toHaveBeenLastCalledWith('light');
});

it('stays light and touches neither storage nor the page while unavailable', () => {
  const env = environment({ available: false, readStored: vi.fn(() => 'dark') });
  const colorMode = createColorMode(env);

  colorMode.start();
  colorMode.toggle();

  expect(colorMode.available).toBe(false);
  expect(colorMode.mode.value).toBe('light');
  expect(colorMode.label.value).toBe('Dark mode');
  expect(env.readStored).not.toHaveBeenCalled();
  expect(env.writeStored).not.toHaveBeenCalled();
  expect(env.apply).not.toHaveBeenCalled();
});
