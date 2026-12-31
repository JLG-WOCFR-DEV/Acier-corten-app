import type { Data } from './workbench/types';

type StudyRun = Data | null | undefined;

/**
 * Identity of a study block beside a run. The stability and cycle blocks are siblings and may read the same run:
 * without their own name they would share one React key, and copies pile up at each update.
 */
export const studyKey = (
  study: 'stability' | 'cycle',
  path: string,
  panel: number,
  run: StudyRun,
  revision: string | null | undefined,
) => JSON.stringify([study, path, panel, run?.id, revision, !!run?.current]);
