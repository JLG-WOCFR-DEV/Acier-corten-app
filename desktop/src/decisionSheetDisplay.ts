export type DecisionStatus = 'ready' | 'review' | 'missing' | 'blocked';

export type DecisionQuestionItem = {
  id: string;
  question: string;
  status: DecisionStatus;
  status_label: string;
  summary: string;
  missing_proof: string | null;
  evidence: string[];
  next_action: string | null;
};

export type DecisionSheetData = {
  schema_version: 1;
  purpose: 'project_decision_sheet';
  no_average_score: true;
  revision_id: string | null;
  dirty: boolean;
  overall_status: DecisionStatus;
  overall_label: string;
  counts: Record<DecisionStatus, number>;
  questions: DecisionQuestionItem[];
};

const ICONS: Record<DecisionStatus, string> = {
  ready: '✓',
  review: '◐',
  missing: '○',
  blocked: '●',
};

const TONES: Record<DecisionStatus, 'neutral' | 'warning' | 'danger'> = {
  ready: 'neutral',
  review: 'warning',
  missing: 'warning',
  blocked: 'danger',
};

const ACTION_LABELS: Record<string, string> = {
  analyze: 'Aller au motif',
  cutting: 'Voir la découpe',
  preview: 'Mesurer le vis-à-vis',
  workshop: 'Ouvrir le profil atelier',
  mechanics: 'Voir la mécanique',
  // Done in the dossier tab, where the sheet is shown: plain text, not a button.
  transmit: 'Préparer la transmission',
  record_reply: 'Enregistrer la réponse d’Oxymax',
  lift_reservations: 'Lever les réserves avec Oxymax',
  apply_rules: 'Reporter les règles au profil atelier',
};

const DOSSIER_ACTIONS = new Set(['transmit', 'record_reply', 'lift_reservations', 'apply_rules']);

export function decisionActionInDossier(action: string | null): boolean {
  return action !== null && DOSSIER_ACTIONS.has(action);
}

export function decisionIcon(status: DecisionStatus): string {
  return ICONS[status];
}

export function decisionTone(status: DecisionStatus): 'neutral' | 'warning' | 'danger' {
  return TONES[status];
}

export function decisionActionLabel(action: string | null): string | null {
  return action ? (ACTION_LABELS[action] ?? null) : null;
}

export function decisionCountSummary(counts: Record<DecisionStatus, number>): string {
  const parts: string[] = [];
  if (counts.blocked) parts.push(`${counts.blocked} bloqué${counts.blocked > 1 ? 's' : ''}`);
  if (counts.missing)
    parts.push(`${counts.missing} preuve${counts.missing > 1 ? 's' : ''} manquante${counts.missing > 1 ? 's' : ''}`);
  if (counts.review) parts.push(`${counts.review} à revoir`);
  if (counts.ready) parts.push(`${counts.ready} réuni${counts.ready > 1 ? 'es' : 'e'}`);
  return parts.join(' · ');
}
