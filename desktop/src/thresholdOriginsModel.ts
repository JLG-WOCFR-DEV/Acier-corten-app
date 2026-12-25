/** Words of the threshold list (threshold_origins.py). */
type Row = { origin: string; origin_text: string; confirmed: boolean };

/** Source of a threshold and whether the workshop confirmed it: nothing else can be « confirmé ». */
export function originState(row: Row): { label: string; tone: 'neutral' | 'warning' } {
  if (row.origin === 'workshop')
    return row.confirmed
      ? { label: row.origin_text + ', confirmé', tone: 'neutral' }
      : { label: row.origin_text + ', non confirmé', tone: 'warning' };
  if (row.origin === 'default') return { label: row.origin_text + ', provisoire', tone: 'warning' };
  return { label: row.origin_text, tone: 'neutral' };
}

/** 2026-12-01 → 1er décembre 2026, whatever the time zone. */
export function dayText(day: string): string {
  const date = new Date(day + 'T12:00:00Z');
  return Number.isNaN(date.getTime())
    ? day
    : date
        .toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
        .replace(/^1 /, '1er ');
}

type Perform = (payload: Record<string, unknown>) => Promise<unknown>;
/** Takes a past rule back, then analyses again: the thresholds on screen are never those of the other rule. */
export async function takeBackRule(
  perform: Perform,
  rule: { path: string; expected: string; rule: string; history: string },
): Promise<'unchanged' | 'to_analyse' | 'done'> {
  if (!(await perform({ operation: 'restore_workshop_rule', ...rule }))) return 'unchanged';
  return (await perform({ operation: 'analyze', path: rule.path })) ? 'done' : 'to_analyse';
}
