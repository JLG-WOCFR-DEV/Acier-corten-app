import { beginCalculation, advanceCalculation, type CalculationProgress } from '../calculationProgress';
import { createNativeWorkerTransport } from '../services/nativeWorker';
import { useState, useCallback, useRef } from 'react';
import { errorMessage, parseError } from '../actionableError';
import { calculationJournal } from '../cancellationDisplay';
import { recordDebug } from '../debugLog';
import { projectNeedsVerification } from '../journeyMessages';
import { journalMutationRequest, type ProjectContext } from '../projectSession';
import type { Data, Setter } from '../workbench/types';
import type { useProject } from './useProject';
import { useWorker } from './useWorker';
import type { WorkerCallbacks } from '../workerSession';

const CALCULATION_INVALIDATING_OPS = new Set([
  'configure',
  'apply_correction',
  'apply_privacy_variant',
  'set_import_framing',
  'straighten_photo',
  'apply_import_candidate',
  'undo',
  'redo',
  'apply_recipe',
  'restore_workshop_rule',
]);

/** What a successful action says when nothing else does: its screen changes, which is silent for who does not see it. */
const ENDINGS: Record<string, string> = {
  configure: 'Réglages enregistrés.',
  analyze: 'Analyse terminée.',
  open_project: 'Projet ouvert.',
  propose_correction: 'Correction à examiner avant de l’appliquer.',
  apply_correction: 'Correction appliquée.',
  apply_privacy_variant: 'Dessin densifié et vis-à-vis mesuré de nouveau.',
  undo: 'Correction annulée.',
  redo: 'Correction rétablie.',
  measure_privacy: 'Mesure d’intimité terminée.',
  export_trial_coupon: 'Coupon d’essai enregistré.',
  record_coupon_reading: 'Relevé ajouté au coupon.',
  add_coupon_photo: 'Photo jointe au coupon.',
  withdraw_coupon_photo: 'Photo retirée du projet.',
  record_supplier_quote: 'Devis enregistré.',
  restore_workshop_rule: 'Règle du profil atelier rétablie.',
};
/** Answers that carry the project's new data beside their own result. */
const METADATA_OPS = [
  'save_workshop_profile',
  'save_dossier_inputs',
  'measure_privacy',
  'apply_supplier_rules',
  'export_trial_coupon',
  'record_coupon_reading',
  'record_supplier_quote',
  'add_coupon_photo',
  'withdraw_coupon_photo',
];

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
    setProgressLine,
    setManagedCreationInterrupted,
    cancelStaleCalculation,
  }: {
    setCurrentOperation: Setter<string>;
    /** The last line that only tells how far a running operation is. */
    setProgressLine?: Setter<string>;
    setManagedCreationInterrupted: Setter<boolean>;
    cancelStaleCalculation?: () => void;
  },
): Omit<WorkerCallbacks<ProjectContext>, 'busy'> & { prepare: (payload: Data) => Data } {
  return {
    // Read the latest snapshot: applyFraming chains analyze before React renders the framing result.
    prepare: (payload) => journalMutationRequest(project.latest(), payload),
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
      if (operation === 'search_reinforcements') setLivePreview(null);
      if (
        (METADATA_OPS.includes(operation) && response.project_snapshot) ||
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
        // Only a snapshot carries a project; a report may name one, and adopting it would empty the screen.
        typeof response.project === 'object' &&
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
      } else {
        recordDebug('info', `${operation} terminé`);
        const ending = ENDINGS[operation];
        if (ending) setMessages((current) => [...current, ending]);
        if (CALCULATION_INVALIDATING_OPS.has(operation)) cancelStaleCalculation?.();
      }
      return true;
    },
    error: (error, payload) => {
      const parsed = parseError(error);
      if (payload.operation === 'search_reinforcements') setLivePreview(null);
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
    progress: (data) => {
      // The best screened geometry of a running search: a live preview, never a proposal.
      if (data.search_preview !== undefined) setLivePreview(data.search_preview);
      const line = String(data.message ?? data.stage);
      setProgressLine?.(line);
      setMessages((messages) => [...messages.slice(-30), line]);
    },
  };
}

/** The worker session bound to the open project. */
export function useProjectWorker(input: Input) {
  const [progress, setProgress] = useState<CalculationProgress | null>(null);
  const [currentOperation, setCurrentOperation] = useState('');
  const [progressLine, setProgressLine] = useState('');
  const [managedCreationInterrupted, setManagedCreationInterrupted] = useState(false);
  const calculatingRef = useRef(false);
  const cancelCalcRef = useRef<() => Promise<unknown>>(async () => undefined);
  const callbacks = createProjectWorkerCallbacks(input, {
    setCurrentOperation,
    setProgressLine,
    setManagedCreationInterrupted,
    cancelStaleCalculation: () => {
      if (!calculatingRef.current) return;
      recordDebug('info', 'Calcul mécanique précédent annulé suite à une modification du projet');
      input.setMessages((messages) => [
        ...messages,
        'Calcul mécanique précédent annulé : la géométrie ou les réglages ont changé.',
      ]);
      void cancelCalcRef.current().catch(() => {});
    },
  });
  const worker = useWorker(input.native, callbacks);
  const [transport] = useState(() => createNativeWorkerTransport(true));
  const calculation = useWorker<ProjectContext & { path?: string }>(
    input.native,
    {
      prepare: callbacks.prepare,
      capture: () => ({ ...input.project.capture(), path: input.project.data?.path }),
      current: (context) => context.path === input.project.data?.path,
      start: () => {
        setProgress(beginCalculation(performance.now(), input.project.data?.project.name));
        input.setError('');
        input.setMessages((messages) => [...messages, 'Calcul mécanique lancé.']);
      },
      progress: callbacks.progress,
      activity: (event) => {
        const now = performance.now();
        setProgress((current) => current && advanceCalculation(current, event, now));
      },
      result: (value, payload, context) => {
        if (input.project.data?.project.updated_utc > value.project.updated_utc) return false;
        if (!input.project.refreshMetadata(value, { ...input.project.capture(), edits: context.edits }, true)) {
          input.setMessages((messages) => [
            ...messages,
            'Calcul terminé. Rouvrez le projet pour actualiser son historique.',
          ]);
          return false;
        }
        const run =
          (Array.isArray(value.runs) ? value.runs.find((item: Data) => item.panel === payload.panel) : undefined) ??
          value.runs?.[0];
        input.setMessages((messages) => [...messages, calculationJournal(run).text]);
        return true;
      },
      error: (e) => input.setError(errorMessage(e)),
    },
    transport,
  );
  calculatingRef.current = calculation.busy;
  cancelCalcRef.current = calculation.cancel;
  const ordinaryPerform = worker.perform,
    calculationPerform = calculation.perform;
  const perform = useCallback(
    (payload: Data) =>
      payload.operation === 'calculate'
        ? calculationPerform({ ...payload, interactive: true })
        : ordinaryPerform(payload),
    [ordinaryPerform, calculationPerform],
  );
  return {
    ...worker,
    perform,
    calculating: calculation.busy,
    calculationProgress: calculation.busy ? progress : null,
    cancelCalculation: calculation.cancel,
    currentOperation,
    progressLine,
    managedCreationInterrupted,
  };
}
