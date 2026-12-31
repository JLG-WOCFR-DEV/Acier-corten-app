import { useEffect, useRef } from 'react';
import { ActionIcon } from '../ActionIcon';
import { errorMessage, isMissingProjectsFolderError, operationIssue, parseError } from '../actionableError';
import IssueNotice from '../IssueNotice';
import { recoveryActions } from '../recoveryActions';
import type { Data } from '../workbench/types';

type IssueBlockProps = {
  error: string;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  data: Data | null;
  unconfirmedProject: boolean;
  managedCreationInterrupted: boolean;
  creationOffer: Data | null;
  repairOffer: Data | null;
  recoveryPath: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  onShowLibrary: () => Promise<void>;
  onChooseProjectsFolder?: () => Promise<void>;
  onDebug: () => void;
  onDismiss: () => void;
};

/** The current operation error with the recoveries it allows: creation, journal repair, pending write, verification. */
export function IssueBlock({
  error,
  native,
  busy,
  unsaved,
  data,
  unconfirmedProject,
  managedCreationInterrupted,
  creationOffer,
  repairOffer,
  recoveryPath,
  perform,
  onShowLibrary,
  onChooseProjectsFolder,
  onDebug,
  onDismiss,
}: IssueBlockProps) {
  // The notice sits above the page: asked from far down a list, it would open out of sight.
  const actions = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    actions.current?.closest('.issue-notice')?.scrollIntoView({ block: 'nearest' });
  }, [error]);
  return (
    <IssueNotice alert issue={operationIssue(error)}>
      {native && onChooseProjectsFolder && isMissingProjectsFolderError(error) && (
        <button disabled={busy} onClick={() => void onChooseProjectsFolder()}>
          <ActionIcon name="open" />
          Choisir un dossier
        </button>
      )}
      {native && managedCreationInterrupted && (
        <button disabled={busy} onClick={() => void onShowLibrary()}>
          <ActionIcon name="library" />
          Voir les préparations
        </button>
      )}
      {creationOffer?.creation && (
        <>
          {creationOffer.creation.can_finish && (
            <button
              disabled={busy || unsaved}
              onClick={() =>
                perform({
                  operation: 'resolve_project_creation',
                  path: creationOffer.path,
                  expected_creation_context: creationOffer.creation.context_sha256,
                  mode: 'finish',
                })
              }
            >
              <ActionIcon name="reset" /> Terminer la création
            </button>
          )}
          {creationOffer.creation.can_abandon && (
            <button
              disabled={busy}
              onClick={() =>
                perform({
                  operation: 'resolve_project_creation',
                  path: creationOffer.path,
                  expected_creation_context: creationOffer.creation.context_sha256,
                  mode: 'abandon',
                })
              }
            >
              <ActionIcon name="pause" /> Conserver la préparation et arrêter
            </button>
          )}
          {creationOffer.creation.state === 'published' && (
            <button
              disabled={busy || unsaved}
              onClick={() => perform({ operation: 'open_project', path: creationOffer.path })}
            >
              <ActionIcon name="open" /> Ouvrir le projet créé
            </button>
          )}
        </>
      )}
      {repairOffer?.recovery && (
        <>
          {repairOffer.recovery.state === 'needed' &&
            parseError(error).code !== 'future_schema' &&
            !repairOffer.recovery.can_current &&
            !repairOffer.recovery.can_previous && (
              <p>
                Aucune copie valide dans ce dossier. Ses fichiers sont conservés : choisissez Outils, puis « Restaurer
                une sauvegarde complète ».
              </p>
            )}
          {(repairOffer.recovery.state === 'interrupted' || repairOffer.recovery.can_current) && (
            <button
              disabled={busy || unsaved}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: repairOffer.path,
                  expected_repair_context: repairOffer.recovery.context_sha256,
                  project_copy: 'current',
                })
              }
            >
              <ActionIcon name="reset" /> Récupérer le projet
            </button>
          )}
          {repairOffer.recovery.can_previous && (
            <button
              disabled={busy || unsaved}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: repairOffer.path,
                  expected_repair_context: repairOffer.recovery.context_sha256,
                  project_copy: 'previous',
                })
              }
            >
              <ActionIcon name="reset" /> Récupérer la copie précédente
            </button>
          )}
        </>
      )}
      {recoveryPath &&
        !repairOffer &&
        !creationOffer &&
        !managedCreationInterrupted &&
        recoveryActions(errorMessage(error)).map((action) => (
          <button key={action} onClick={() => perform({ operation: action, path: recoveryPath })}>
            {action === 'recover_project' ? 'Restaurer la copie validée' : 'Reprendre l’écriture en attente'}
          </button>
        ))}
      {native && data && unconfirmedProject && (
        <button disabled={busy || unsaved} onClick={() => void perform({ operation: 'open_project', path: data.path })}>
          Vérifier le projet
        </button>
      )}
      <span ref={actions} hidden />
      <button onClick={onDebug}>Consulter le journal</button>
      <button onClick={onDismiss}>Fermer</button>
    </IssueNotice>
  );
}
