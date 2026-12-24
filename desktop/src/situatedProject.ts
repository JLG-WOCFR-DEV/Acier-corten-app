import type { ProjectSnapshot } from './services/contracts/project.ts';
import type { Site } from './siteForm.ts';

/** What the project brings to a situation view. */
export type SituatedProject = {
  /** Keeps the photo of one project, for the session. */
  key: string;
  site: Site | null;
  panels: number;
  /** Scene of the recorded sightline measurement. */
  measured?: Record<string, unknown>;
};
type SituatedSnapshot = Pick<(typeof ProjectSnapshot)['Type'], 'path' | 'project' | 'report' | 'privacy_measurement'>;
/** The site is recorded beside the project's settings, not in them. */
export const situatedProject = (snapshot: SituatedSnapshot): SituatedProject => {
  const panels = (snapshot.report as { panels?: unknown } | null)?.panels;
  return {
    key: snapshot.path,
    site: snapshot.project.site ?? null,
    panels: Array.isArray(panels) ? panels.length : 1,
    measured: snapshot.privacy_measurement?.scene,
  };
};
