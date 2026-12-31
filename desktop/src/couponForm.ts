import { numberFieldText } from './decimalComma';
import type { CouponRecordData } from './services/contracts/trialCoupon';

export type CouponEntry = { value: string; uncertainty: string; observation: string };
export type CouponEntries = Record<string, CouponEntry>;
export const EMPTY_ENTRY: CouponEntry = { value: '', uncertainty: '', observation: '' };

const decimal = (typed: string) => (typed.trim() ? Number(numberFieldText(typed)) : null);

/** The specimens filled in, or the first one that cannot be kept and why. */
export function readEntries(
  specimens: CouponRecordData['specimens'],
  entries: CouponEntries,
): { rows: { id: string; value: number | null; uncertainty: number | null; observation: string }[]; issue: string } {
  const rows = [];
  for (const { id } of specimens) {
    const entry = entries[id];
    const observation = entry?.observation.trim() ?? '';
    if (!entry || (!entry.value.trim() && !entry.uncertainty.trim() && !observation)) continue;
    const value = decimal(entry.value),
      uncertainty = decimal(entry.uncertainty);
    if ((value === null) !== (uncertainty === null))
      return { rows: [], issue: `${id} : indiquez la mesure et son incertitude ensemble.` };
    if (value !== null && !(value >= 0)) return { rows: [], issue: `${id} : mesure illisible.` };
    if (uncertainty !== null && !(uncertainty > 0))
      return { rows: [], issue: `${id} : une mesure a toujours une incertitude, même faible.` };
    rows.push({ id, value, uncertainty, observation });
  }
  return { rows, issue: rows.length ? '' : 'Remplissez au moins une éprouvette.' };
}
