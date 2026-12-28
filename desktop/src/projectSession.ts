/** Project snapshots and the editable local copy remain distinct. */
import type { WorkerData } from './workerSession.ts';
export type ProjectContext = { selection: number; edits: number };
export type ProjectSession = {
  data: WorkerData | null;
  config: WorkerData | null;
  unsaved: boolean;
  selection: number;
  edits: number;
};
export const emptyProjectSession = (): ProjectSession => ({
  data: null,
  config: null,
  unsaved: false,
  selection: 0,
  edits: 0,
});
export const projectContext = (state: ProjectSession): ProjectContext => ({
  selection: state.selection,
  edits: state.edits,
});
export const currentProjectContext = (state: ProjectSession, context: ProjectContext) =>
  state.selection === context.selection;
export function editProjectConfig(state: ProjectSession, config: WorkerData | null): ProjectSession {
  return { ...state, config, edits: state.edits + 1 };
}
export function adoptProject(state: ProjectSession, value: WorkerData, context?: ProjectContext): ProjectSession {
  if (context && !currentProjectContext(state, context)) return state;
  if (context && state.data?.path === value.path && state.data?.project.updated_utc > value.project.updated_utc)
    return state;
  const edited = !!context && context.edits !== state.edits;
  // Do not switch away from a copy edited while the new project was loading.
  if (edited && state.data?.path !== value.path) return state;
  return {
    data: value,
    config: edited ? state.config : structuredClone(value.project),
    unsaved: edited,
    selection: state.selection + 1,
    edits: state.edits,
  };
}

/** A sidecar save refreshes stored metadata without accepting a local edit. */
export function refreshProjectMetadata(
  state: ProjectSession,
  value: WorkerData,
  context: ProjectContext,
  preserveSelection = false,
): ProjectSession {
  if (!currentProjectContext(state, context) || !state.data || state.data.path !== value.path) return state;
  const edited = state.unsaved || context.edits !== state.edits;
  const physicalKeys = ['source', 'settings', 'raster', 'mechanical', 'active_revision', 'dirty', 'import_framing'];
  if (
    edited &&
    physicalKeys.some((key) => JSON.stringify(state.data!.project[key]) !== JSON.stringify(value.project[key]))
  )
    return state;
  return {
    ...state,
    data: value,
    selection: preserveSelection ? state.selection : state.selection + 1,
    unsaved: edited,
    config: edited
      ? {
          ...state.config,
          updated_utc: value.project.updated_utc,
          review_journal: structuredClone(value.project.review_journal),
        }
      : structuredClone(value.project),
  };
}

/** The loaded project's journal fingerprint is a precondition, never a user setting. */
export const journalMutationOperations = [
  'configure',
  'set_import_framing',
  'straighten_photo',
  'analyze',
  'calculate',
  'apply_import_candidate',
  'apply_correction',
  'apply_privacy_variant',
  'undo',
  'redo',
  'save_workshop_profile',
  'save_settings_draft',
  'dismiss_settings_draft',
  'rename_variant_study',
  'variant_names_history',
  'duplicate_variant_study',
  'create_variant_study',
  'launch_variant_study',
  'resume_variant_study',
  'adopt_recipe',
  'add_recipe_step',
  'update_recipe_step',
  'duplicate_recipe_step',
  'designate_output',
  'undo_recipe',
  'apply_recipe',
  'recover_recipe',
  'duplicate_project',
  'examine_cutting_item',
  'accept_cutting_review',
  'save_dossier_inputs',
  'save_dossier_choices',
  'examine_dossier_item',
  'accept_dossier_review',
  'update_review_people',
  'second_review',
  'revoke_review',
  'freeze_workshop_pieces',
  'prepare_workshop_export',
  'publish_workshop_export',
  'cancel_workshop_export',
  'resume_workshop_export',
  'declare_workshop_sent',
  'measure_privacy',
  'record_supplier_response',
  'apply_supplier_rules',
  'export_trial_coupon',
  'record_coupon_reading',
  'apply_coupon_profile_update',
  'record_supplier_quote',
  'add_coupon_photo',
  'withdraw_coupon_photo',
  'restore_workshop_rule',
];
export function journalMutationRequest(data: WorkerData | null, payload: WorkerData): WorkerData {
  if (!data || data.path !== payload.path || !journalMutationOperations.includes(payload.operation)) return payload;
  if (typeof data.journal_context_sha256 !== 'string' || payload.expected_context !== undefined) return payload;
  return { ...payload, expected_context: data.journal_context_sha256 };
}
