/** Six verdict lines of a panel (verdict.py): status, cited source and the findings behind each line. */
export type VerdictStatus = 'ok' | 'review' | 'blocked';
export type VerdictSource = 'confirmed' | 'declared' | 'default';
export type VerdictLine = {
  criterion: string;
  label: string;
  status: VerdictStatus;
  status_label: string;
  source: VerdictSource;
  source_text: string;
  finding_indices: number[];
  codes: string[];
  detail: string;
};
export type Verdict = {
  schema_version: 1;
  status: VerdictStatus;
  label: string;
  source: VerdictSource;
  criteria: VerdictLine[];
};
export type VerdictRow<F> = {
  criterion: string;
  label: string;
  status: VerdictStatus;
  statusLabel: string;
  icon: string;
  tone: 'neutral' | 'warning' | 'danger';
  source: string;
  detail: string;
  findings: F[];
};

const ICONS: Record<VerdictStatus, string> = { ok: '✓', review: '◐', blocked: '●' };
const TONES = { ok: 'neutral', review: 'warning', blocked: 'danger' } as const;

/** Rows to show, or null for an analysis that predates the per-criterion verdict. */
export function verdictRows<F>(verdict: Verdict | null | undefined, findings: F[]): VerdictRow<F>[] | null {
  if (!verdict || verdict.schema_version !== 1 || !Array.isArray(verdict.criteria)) return null;
  return verdict.criteria.map((line) => ({
    criterion: line.criterion,
    label: line.label,
    status: line.status,
    statusLabel: line.status_label,
    icon: ICONS[line.status],
    tone: TONES[line.status],
    source: 'Source des seuils : ' + line.source_text,
    detail: line.detail,
    findings: line.finding_indices.map((i) => findings[i]).filter((f): f is F => f !== undefined),
  }));
}

/** Overall badge: never an unqualified « Découpable » while a source stays provisional (verdict.py). */
export function verdictBadge(verdict: Verdict): { label: string; tone: 'neutral' | 'warning' | 'danger' } {
  return { label: verdict.label, tone: TONES[verdict.status] };
}
