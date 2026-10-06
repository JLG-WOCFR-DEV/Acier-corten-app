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
