import { useCallback, useEffect, useRef, useState, type SetStateAction } from 'react';
import {
  adoptProject,
  currentProjectContext,
  editProjectConfig,
  emptyProjectSession,
  projectContext,
  refreshProjectMetadata,
  type ProjectContext,
  type ProjectSession,
} from '../projectSession';
import type { WorkerData } from '../workerSession';

export function useProject() {
  const [state, render] = useState(emptyProjectSession);
  const current = useRef(state);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      current.current = { ...current.current, selection: current.current.selection + 1 };
    };
  }, []);
  // Update the ref synchronously so events in the same tick see the new copy.
  const commit = useCallback((next: ProjectSession) => {
    current.current = next;
    render(next);
  }, []);
  const setConfig = useCallback(
    (value: SetStateAction<WorkerData | null>) => {
      const previous = current.current;
      const config = typeof value === 'function' ? value(previous.config) : value;
      commit(editProjectConfig(previous, config));
    },
    [commit],
  );
  const setUnsaved = useCallback((value: boolean) => commit({ ...current.current, unsaved: value }), [commit]);
  const adopt = useCallback(
    (value: WorkerData, context?: ProjectContext) => {
      if (!mounted.current) return false;
      const next = adoptProject(current.current, value, context);
      if (next === current.current) return false;
      commit(next);
      return true;
    },
    [commit],
  );
  const capture = useCallback(() => projectContext(current.current), []);
  // The adopted snapshot before React renders it: a request chained after a mutation needs its journal context.
  const latest = useCallback(() => current.current.data, []);
  const refreshMetadata = useCallback(
    (value: WorkerData, context: ProjectContext, preserveSelection = false) => {
      if (!mounted.current) return false;
      const next = refreshProjectMetadata(current.current, value, context, preserveSelection);
      if (next === current.current) return false;
      commit(next);
      return true;
    },
    [commit],
  );
  const matches = useCallback(
    (context: ProjectContext) => mounted.current && currentProjectContext(current.current, context),
    [],
  );
  const beginSelection = useCallback(() => {
    commit({ ...current.current, selection: current.current.selection + 1 });
    return projectContext(current.current);
  }, [commit]);
  return { ...state, setConfig, setUnsaved, adopt, refreshMetadata, capture, latest, matches, beginSelection };
}
