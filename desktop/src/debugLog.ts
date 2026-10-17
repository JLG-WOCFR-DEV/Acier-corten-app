export type DebugLevel = 'info' | 'error' | 'graphics';
export type DebugEvent = { at: string; level: DebugLevel; text: string };

const limit = 80;
let events: DebugEvent[] = [];
const listeners = new Set<(events: DebugEvent[]) => void>();

export function pushDebug(
  current: DebugEvent[],
  level: DebugLevel,
  text: string,
  at = new Date().toISOString(),
): DebugEvent[] {
  return [...current, { at, level, text: text.replace(/\s+/g, ' ').trim() }].slice(-limit);
}

export function formatDebug(rows: DebugEvent[]) {
  return rows.map((row) => `${row.at} ${row.level} ${row.text}`).join('\n');
}

export function currentDebug() {
  return events;
}

export function recordDebug(level: DebugLevel, text: string) {
  events = pushDebug(events, level, text);
  listeners.forEach((listener) => listener(events));
}

export function subscribeDebug(listener: (events: DebugEvent[]) => void) {
  listeners.add(listener);
  listener(events);
  return () => {
    listeners.delete(listener);
  };
}

export function resetDebug() {
  events = [];
  listeners.forEach((listener) => listener(events));
}
