import { ActionIcon } from './ActionIcon';
import './localProjects.css';

export type CreationPreparation = {
  path: string;
  name: string;
  creation: { state: string; context_sha256: string; can_finish: boolean; can_abandon: boolean };
};
export type UnreadableCreation = {
  path: string;
  reason: string;
  repair?: {
    name: string;
    state: 'needed' | 'interrupted';
    context_sha256: string;
    choices: ('prepared' | 'published')[];
    can_recover: boolean;
    can_quarantine: boolean;
    can_resume: boolean;
    can_stop: boolean;
  };
};

export default function CreationPreparations({
  preparations,
  unreadable,
  busy,
  unsaved,
  perform,
  onRefresh,
}: {
  preparations: CreationPreparation[];
  unreadable: UnreadableCreation[];
  busy: boolean;
  unsaved: boolean;
  perform?: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
  onRefresh?: () => void;
}) {
  if (!preparations.length && !unreadable.length) return null;
  async function resolve(row: CreationPreparation, mode: 'finish' | 'abandon') {
    const result = await perform?.({
      operation: 'resolve_project_creation',
      path: row.path,
      expected_creation_context: row.creation.context_sha256,
      mode,
    });
    if (result?.state === 'abandoned') onRefresh?.();
  }
  async function repair(
    row: UnreadableCreation,
    mode: 'recover' | 'quarantine' | 'resume' | 'stop',
    copy?: 'prepared' | 'published',
  ) {
    if (!row.repair) return;
    const result = await perform?.({
      operation: 'resolve_project_creation_repair',
      path: row.path,
      expected_repair_context: row.repair.context_sha256,
      mode,
      ...(copy ? { project_copy: copy } : {}),
    });
    if (result?.state === 'quarantined') onRefresh?.();
  }
  return (
    <section className="library-drafts creation-preparations" aria-labelledby="creation-preparations-title">
      <h2 id="creation-preparations-title">Créations à terminer</h2>
      <ul>
        {preparations.map((row) => (
          <li key={row.path}>
            <div>
              <strong>{row.name}</strong>
              <small>{row.creation.can_finish ? 'Copie prête' : 'Préparation conservée'}</small>
            </div>
            <div className="local-project-actions">
              {row.creation.can_finish && (
                <button disabled={busy || unsaved || !perform} onClick={() => void resolve(row, 'finish')}>
                  <ActionIcon name="reset" />
                  Terminer
                </button>
              )}
              {row.creation.can_abandon && (
                <button disabled={busy || !perform} onClick={() => void resolve(row, 'abandon')}>
                  <ActionIcon name="pause" />
                  Conserver et arrêter
                </button>
              )}
              <details>
                <summary>Emplacement</summary>
                <code>{row.path}</code>
              </details>
            </div>
          </li>
        ))}
      </ul>
      {unreadable.map((row) => (
        <div key={row.path} className="creation-repair">
          <strong>{row.repair?.name ?? 'Préparation à examiner'}</strong>
          <div className="local-project-actions">
            {row.repair?.can_recover &&
              row.repair.choices.map((copy) => (
                <button
                  key={copy}
                  disabled={busy || unsaved || !perform}
                  onClick={() => void repair(row, 'recover', copy)}
                >
                  <ActionIcon name="reset" />
                  {row.repair!.choices.length > 1
                    ? copy === 'prepared'
                      ? 'Récupérer la préparation'
                      : 'Récupérer le projet'
                    : 'Récupérer une copie'}
                </button>
              ))}
            {row.repair?.can_resume && (
              <button disabled={busy || unsaved || !perform} onClick={() => void repair(row, 'resume')}>
                <ActionIcon name="reset" />
                Reprendre
              </button>
            )}
            {row.repair?.can_quarantine && (
              <button disabled={busy || !perform} onClick={() => void repair(row, 'quarantine')}>
                <ActionIcon name="pause" />
                Conserver et écarter
              </button>
            )}
            {row.repair?.can_stop && (
              <button disabled={busy || !perform} onClick={() => void repair(row, 'stop')}>
                <ActionIcon name="pause" />
                Conserver et arrêter
              </button>
            )}
          </div>
          <details>
            <summary>Préparation à examiner</summary>
            <p>{row.reason}</p>
            <code>{row.path}</code>
          </details>
        </div>
      ))}
    </section>
  );
}
