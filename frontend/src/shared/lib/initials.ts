// First character of each non-blank name part; spread keeps astral characters whole.
export function initials(parts: readonly string[]): string {
  return parts
    .map((part) => [...part.trim()][0] ?? '')
    .join('')
    .toUpperCase();
}
