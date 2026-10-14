type Panel = {
  geometry_status: string;
  findings: { code: string; severity: string }[];
  dxf_roundtrip?: { passed: boolean };
};
type Context = {
  native: boolean;
  unconfirmed?: boolean;
  busy: boolean;
  unsaved: boolean;
  dirty: boolean;
  hasRevision: boolean;
  pendingPreview: boolean;
  panel?: Panel;
};
export type CuttingReadiness = {
  canExport: boolean;
  title: string;
  next: string;
  tone: 'neutral' | 'warning' | 'danger';
};

export function cuttingReadiness(context: Context): CuttingReadiness {
  const { native, busy, unsaved, dirty, hasRevision, pendingPreview, panel } = context;
  const blocked = (title: string, next: string, tone: CuttingReadiness['tone'] = 'neutral') => ({
    canExport: false,
    title,
    next,
    tone,
  });
  if (!native) return blocked('Lecture seule', 'Utilisez l’application installée pour corriger et exporter.');
  if (busy) return blocked('Action en cours', 'Attendez sa fin avant d’exporter.');
  if (context.unconfirmed)
    return blocked('Projet à vérifier', 'Rouvrez le projet avant de préparer ses fichiers.', 'warning');
  if (unsaved) return blocked('Saisie à enregistrer', 'Enregistrez, puis réanalysez.', 'warning');
  if (dirty || !hasRevision || !panel)
    return blocked('Analyse à refaire', 'Analysez le panneau pour préparer ses fichiers.', 'warning');
  if (pendingPreview)
    return blocked('Aperçu non appliqué', 'Appliquez la correction ou abandonnez son aperçu.', 'warning');
  if (panel.geometry_status === 'rejected') {
    const detached = panel.findings.some((f) => f.code === 'DISCONNECTED_METAL' && f.severity === 'error');
    return blocked(
      'Découpe à corriger',
      detached ? 'Reliez les îlots, puis appliquez les ponts.' : 'Corrigez le panneau, puis réanalysez.',
      'danger',
    );
  }
  if (!panel.dxf_roundtrip?.passed)
    return blocked('Contours à vérifier', 'Relancez l’analyse pour vérifier les fichiers.', 'warning');
  const observations = panel.findings.length;
  return {
    canExport: true,
    title: observations ? 'Observations à examiner' : 'Découpe prête pour revue',
    next: observations
      ? `${observations} observation${observations > 1 ? 's' : ''} ${observations > 1 ? 'restent' : 'reste'} à examiner avec l’atelier.`
      : 'Fichiers vérifiés. La revue atelier reste à confirmer.',
    tone: observations ? 'warning' : 'neutral',
  };
}
