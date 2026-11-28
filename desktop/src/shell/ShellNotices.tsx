import type { ReactNode } from 'react';
import { ActionIcon } from '../ActionIcon';
import MachineCapabilities from '../MachineCapabilities';
import type { MachineDiagnostic } from '../machineCapabilitiesModel';
import type { Data } from '../workbench/types';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';

type ShellNoticesProps = {
  capOpen: boolean;
  setCapOpen: (open: boolean) => void;
  shortWindow: boolean;
  capabilities: MachineDiagnostic | null;
  diagnosing: boolean;
  refreshCapabilities: () => Promise<unknown>;
  issue: ReactNode;
  data: Data | null;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
};

/** Under the navigation: machine diagnostic, the current error, then the interrupted journal, command or write. */
export function ShellNotices({
  capOpen,
  setCapOpen,
  shortWindow,
  capabilities,
  diagnosing,
  refreshCapabilities,
  issue,
  data,
  native,
  busy,
  unsaved,
  perform,
}: ShellNoticesProps) {
  return (
    <>
      {capOpen && !shortWindow && (
        <MachineCapabilities
          diagnostic={capabilities}
          native={native}
          diagnosing={diagnosing}
          busy={busy}
          onRefresh={() => void refreshCapabilities()}
        />
      )}
      {capOpen && shortWindow && (
        <Sheet open={capOpen} onOpenChange={setCapOpen}>
          <SheetContent side="right" className="sm:max-w-md">
            <SheetHeader>
              <SheetTitle>Capacités de la machine</SheetTitle>
              <SheetDescription>Diagnostic local. Aucun calcul n’est lancé.</SheetDescription>
            </SheetHeader>
            <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto px-4 pb-6">
              <MachineCapabilities
                diagnostic={capabilities}
                native={native}
                diagnosing={diagnosing}
                busy={busy}
                onRefresh={() => void refreshCapabilities()}
              />
            </div>
          </SheetContent>
        </Sheet>
      )}
      {issue}
      {data?.journal_recovery && (
        <div role="status" className="error">
          <strong>
            {data.journal_recovery.state === 'interrupted' ? 'Récupération à terminer' : 'Historique à récupérer'}
          </strong>
          <p>Les fichiers d’origine seront conservés. Une nouvelle revue sera nécessaire.</p>
          {(data.journal_recovery.state === 'interrupted' || data.journal_recovery.can_current) && (
            <button
              disabled={busy}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: data.path,
                  expected_repair_context: data.journal_recovery.context_sha256,
                  project_copy: 'current',
                })
              }
            >
              <ActionIcon name="reset" />{' '}
              {data.journal_recovery.state === 'interrupted'
                ? 'Terminer la récupération'
                : 'Récupérer le projet affiché'}
            </button>
          )}
          {data.journal_recovery.can_previous && (
            <button
              disabled={busy || unsaved}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: data.path,
                  expected_repair_context: data.journal_recovery.context_sha256,
                  project_copy: 'previous',
                })
              }
            >
              <ActionIcon name="reset" /> Récupérer la copie précédente
            </button>
          )}
        </div>
      )}
      {data?.pending_command && !data.journal_recovery && (
        <div role="status" className="error">
          <strong>Action interrompue</strong>
          <p>La demande reste conservée. Vérifiez le projet avant de continuer.</p>
          {data.pending_command.can_finish && (
            <button
              onClick={() =>
                perform({
                  operation: 'resolve_command',
                  path: data.path,
                  command_id: data.pending_command.request_id,
                  mode: 'finish',
                })
              }
            >
              Terminer l’enregistrement
            </button>
          )}
          <button
            disabled={data.pending_command.publication_pending}
            onClick={() =>
              perform({
                operation: 'resolve_command',
                path: data.path,
                command_id: data.pending_command.request_id,
                mode: 'abandon',
              })
            }
          >
            Conserver l’état et arrêter la demande
          </button>
        </div>
      )}
      {data?.pending_save &&
        !data.journal_recovery &&
        (!data.pending_command || data.pending_command.publication_pending) && (
          <div role="status" className="error">
            <strong>Écriture en attente</strong>
            <details>
              <summary>Détails</summary>
              <span>{data.pending_save}</span>
            </details>
            <button onClick={() => perform({ operation: 'resume_pending_project', path: data.path })}>
              Reprendre explicitement
            </button>
          </div>
        )}
    </>
  );
}
