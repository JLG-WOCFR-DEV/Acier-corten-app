import type { ViewData } from './plateGeometry';
import type { Data } from './workbench/types';
import type { DossierInputData } from './services/contracts/dossierInputs';
export type BendingProject = {
  snapshot: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
};
export function bendingBinding(data: ViewData, project?: BendingProject) {
  const snapshot = project?.snapshot;
  if (
    !snapshot ||
    !data.current ||
    !data.revision_id ||
    data.revision_id !== snapshot.project.active_revision ||
    snapshot.project.dirty
  )
    return null;
  const dimensions = {
    width_mm: data.width_mm,
    height_mm: data.height_mm,
    thickness_mm: data.thickness_mm,
    unit: 'mm' as const,
  };
  const settings = snapshot.project.settings;
  if (
    dimensions.width_mm !== settings.panel_width_mm ||
    dimensions.height_mm !== settings.panel_height_mm ||
    dimensions.thickness_mm !== settings.thickness_mm
  )
    return null;
  const panel = snapshot.cutting_review?.context?.bindings.panels.find((p: Data) => p.panel === data.panel);
  if (!panel?.wkt_sha256) return null;
  return {
    panel: data.panel as 1 | 2 | 3,
    revision_id: data.revision_id,
    geometry_sha256: panel.wkt_sha256 as string,
    dimensions,
  };
}
export function savedBending(data: ViewData, project?: BendingProject) {
  const binding = bendingBinding(data, project),
    state = project?.snapshot.dossier_inputs as DossierInputData | undefined;
  if (!binding || !state) return null;
  return (
    state.inputs.bending.find(
      (row) =>
        row.panel === binding.panel &&
        row.revision_id === binding.revision_id &&
        row.geometry_sha256 === binding.geometry_sha256 &&
        row.dimensions.width_mm === binding.dimensions.width_mm &&
        row.dimensions.height_mm === binding.dimensions.height_mm &&
        row.dimensions.thickness_mm === binding.dimensions.thickness_mm,
    ) ?? null
  );
}
