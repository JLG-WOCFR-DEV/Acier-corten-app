/**
 * Reads that persist nothing and whose result is only worth having for the current view: a newer one
 * replaces a waiting one, they never block an action, and they alone are retried and timed out.
 */
export const TRANSIENT_READS: ReadonlySet<string> = new Set([
  'preview_correction',
  'preview_import',
  'motif_gaps',
  'suggest_readings',
  'project_drawing',
]);
