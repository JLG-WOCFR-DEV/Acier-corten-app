import { useEffect, useRef, useState } from 'react';
import type { ViewData } from '../plateGeometry';
import { acceptSceneResponse, displayedScene, geometryViewMessage } from '../sessionState';
import { sceneReadOperation, type MetalView } from '../shellContract';
import { projectSceneKey } from '../view3dChrome';
import type { Data } from '../workbench/types';

type Input = {
  native: boolean;
  data: Data | null;
  mode: string;
  view: string;
  panel: number;
  /** Selected calculation in the results mode, or null for the geometry. */
  sceneRun: Data | null;
  busy: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
};

type SceneRequests = { attempted: { current: string }; sceneRequest: { current: string } };
type SceneSinks = {
  setScene: (value: { key: string; data: ViewData }) => void;
  setSceneError: (value: string) => void;
  setFailedSceneKey: (value: string) => void;
};

/** One effect evaluation; request identity prevents a late scene from replacing a new selection. */
export function requestProjectScene(input: Input & { sceneKey: string }, requests: SceneRequests, sinks: SceneSinks) {
  const { native, data, mode, view, panel, sceneRun, busy, perform, sceneKey } = input;
  const { attempted, sceneRequest } = requests;
  const { setScene, setSceneError, setFailedSceneKey } = sinks;

  const stressMap = !sceneRun || (sceneRun.data?.execution_status ?? sceneRun.execution_status) === 'completed';
  const wantsScene = sceneReadOperation({
    mode: mode as 'geometry' | 'mechanics' | 'results' | 'variants',
    view: view as MetalView,
    hasData: !!data,
    sceneKey,
    busy: false,
    alreadyAttempted: false,
    hasSceneRun: !!sceneRun,
    stressMap,
  });
  if (!wantsScene || !data) return;
  // The key is recorded before the busy return so a late response cannot attach to a newer selection.
  sceneRequest.current = sceneKey;
  if (busy || attempted.current === sceneKey) return;
  const requestKey = sceneKey;
  attempted.current = requestKey;
  setSceneError('');
  setFailedSceneKey('');
  const waiting = geometryViewMessage(!!data.project.active_revision || !!sceneRun);
  if (waiting) {
    setSceneError(waiting);
    return;
  }
  if (sceneRun?.read_error) {
    setSceneError(String(sceneRun.read_error));
    return;
  }
  if (native) {
    perform({ operation: 'view_3d', path: data.path, panel, run_id: sceneRun?.id ?? null }).then((value) => {
      if (!acceptSceneResponse(requestKey, sceneRequest.current)) return;
      if (value) setScene({ key: requestKey, data: value as ViewData });
      else {
        setSceneError('Vue 3D indisponible pour cette sélection. Le détail figure dans le message d’erreur.');
        setFailedSceneKey(requestKey);
      }
    });
  } else {
    const preview = data.preview_3d?.[sceneRun?.id ?? `geometry-${panel}`];
    if (!acceptSceneResponse(requestKey, sceneRequest.current)) return;
    if (preview) setScene({ key: requestKey, data: preview });
    else setSceneError('Cette démonstration ne contient pas les données 3D de cette sélection.');
  }
}
export function resetSceneAttempt(busy: boolean, attempted: { current: string }) {
  if (busy) return false;
  attempted.current = '';
  return true;
}

/**
 * Geometry or result scene of the selected panel, read once per selection key.
 * A late response never attaches to a newer selection; a failed native read
 * can be retried explicitly. Browser demos read their recorded preview.
 */
export function useProjectScene({ native, data, mode, view, panel, sceneRun, busy, perform }: Input) {
  const [scene, setScene] = useState<{ key: string; data: ViewData } | null>(null),
    [sceneError, setSceneError] = useState('');
  const [sceneRetry, setSceneRetry] = useState(0),
    [failedSceneKey, setFailedSceneKey] = useState('');
  const attempted = useRef('');
  const sceneRequest = useRef('');
  const sceneKey = data ? projectSceneKey(data.path, data.project, panel, sceneRun?.id ?? 'geometry') : '';
  const visibleScene = displayedScene(scene, sceneKey);
  useEffect(() => {
    requestProjectScene(
      { native, data, mode, view, panel, sceneRun, busy, perform, sceneKey },
      { attempted, sceneRequest },
      { setScene, setSceneError, setFailedSceneKey },
    );
  }, [view, data, busy, sceneKey, mode, sceneRetry]);
  const canRetry = native && failedSceneKey === sceneKey;
  function retry() {
    if (!resetSceneAttempt(busy, attempted)) return;
    setFailedSceneKey('');
    setSceneRetry((count) => count + 1);
  }
  return { sceneKey, visibleScene, sceneError, canRetry, retry };
}
