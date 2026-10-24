import { useState } from 'react';
import { errorMessage, parseError } from '../actionableError';
import { calculationJournal } from '../cancellationDisplay';
import { recordDebug } from '../debugLog';
import { projectNeedsVerification } from '../journeyMessages';
import { journalMutationRequest, type ProjectContext } from '../projectSession';
import type { Data, Setter } from '../workbench/types';
import type { useProject } from './useProject';
import { useWorker } from './useWorker';
import type { WorkerCallbacks } from '../workerSession';

type Input = {
  native: boolean;
  project: ReturnType<typeof useProject>;
  adopt: (value: Data, context?: ProjectContext) => boolean;
  setError: Setter<string>;
  setMessages: Setter<string[]>;
  setUnconfirmedProject: Setter<boolean>;
  setProposal: Setter<Data | null>;
  setLivePreview: Setter<Data | null>;
  setRecoveryPath: Setter<string>;
};

/** Project-bound worker callbacks, independent of the React subscription. */
export function createProjectWorkerCallbacks(
  { project, adopt, setError, setMessages, setUnconfirmedProject, setProposal, setLivePreview, setRecoveryPath }: Input,
  {
    setCurrentOperation,
    setManagedCreationInterrupted,
  }: {
    setCurrentOperation: Setter<string>;
    setManagedCreationInterrupted: Setter<boolean>;
  },
): Omit<WorkerCallbacks<ProjectContext>, 'busy'> & { prepare: (payload: Data) => Data } {
  return {
    prepare: (payload) => journalMutationRequest(project.data, payload),
    capture: project.capture,
    current: project.matches,
    start: (payload) => {
      setCurrentOperation(String(payload.operation ?? ''));
      setError('');
      setMessages([]);
      recordDebug('info', `${String(payload.operation ?? 'opération')} demandé`);
    },
    result: (response, payload, context) => {
      const operation = String(payload.operation ?? 'opération');
      if (
        (['save_workshop_profile', 'save_dossier_inputs'].includes(operation) && response.project_snapshot) ||
        (operation === 'repair_journal' && payload.project_copy !== 'previous' && project.data?.path === response.path)
      ) {
        if (!project.refreshMetadata(response.project_snapshot ?? response, context)) {
          setUnconfirmedProject(true);
          setError(
            operation === 'repair_journal'
              ? 'Le projet est récupéré. Votre saisie reste conservée ; rouvrez le projet pour vérifier ses données.'
              : 'Les données sont enregistrées. Votre saisie reste conservée ; rouvrez le projet pour vérifier ses données.',
          );
        } else {
          if (operation === 'repair_journal') setUnconfirmedProject(false);
          setProposal(null);
          setLivePreview(null);
        }
      }
      if (
        response.project &&
        (operation !== 'repair_journal' ||
          payload.project_copy === 'previous' ||
          project.data?.path !== response.path) &&
        !adopt(response, context)
      ) {
        setError(
          'Le projet reçu n’a pas remplacé votre saisie modifiée pendant le chargement. Enregistrez ou abandonnez cette copie, puis rouvrez le projet.',
        );
        return false;
      }
      if (operation === 'calculate') {
        const run = Array.isArray(response?.runs)
          ? response.runs.find((item: Data) => item.panel === payload.panel)
          : undefined;
        const line = calculationJournal(run);
        recordDebug(line.level, line.text);
        if (line.level === 'error') setMessages((current) => [...current, line.text]);
      } else recordDebug('info', `${operation} terminé`);
      return true;
    },
    error: (error, payload) => {
      const parsed = parseError(error);
      setManagedCreationInterrupted(
        String(payload.operation) === 'resolve_project_creation_repair' ||
          (['create_motif_draft', 'create_generated_svg_draft', 'duplicate_project'].includes(
            String(payload.operation),
          ) &&
            !['review_journal_pending', 'review_journal_conflict'].includes(parsed.code ?? '')),
      );
      if (projectNeedsVerification(String(payload.operation ?? ''), parsed.code, parsed.message))
        setUnconfirmedProject(true);
      recordDebug('error', `${String(payload.operation ?? 'opération')} : ${errorMessage(error)}`);
      setRecoveryPath(
        String(payload.operation) === 'resolve_project_creation_repair'
          ? ''
          : typeof payload.path === 'string'
            ? payload.path
            : typeof payload.destination === 'string'
              ? payload.destination
              : '',
      );
      setError(String(error));
    },
    progress: (data) => setMessages((messages) => [...messages.slice(-30), String(data.message ?? data.stage)]),
  };
}

/** The worker session bound to the open project. */
export function useProjectWorker(input: Input) {
  const [currentOperation, setCurrentOperation] = useState('');
  const [managedCreationInterrupted, setManagedCreationInterrupted] = useState(false);
  const worker = useWorker(
    input.native,
    createProjectWorkerCallbacks(input, {
      setCurrentOperation,
      setManagedCreationInterrupted,
    }),
  );
  return { ...worker, currentOperation, managedCreationInterrupted };
}
