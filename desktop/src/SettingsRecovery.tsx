import IssueNotice from './IssueNotice';
import { preferencesStorage } from './services/preferencesStore';
import { errorMessage, operationIssue } from './actionableError';
import { useEffect, useRef, useState } from 'react';
import {
  abandonedCopies,
  editingKey,
  editingStatus,
  editingValues,
  makeEditingCopy,
  readEditingCopy,
  type EditingCopy,
} from './settingsRecoveryModel';
type Data = Record<string, any>;
/** Nothing failed: the entry waits for a choice about the copy of an earlier session. */
const EARLIER_COPY =
  'Une copie antérieure attend votre choix : cette saisie n’est pas copiée d’ici là. Écartez la copie, ou abandonnez la saisie pour la restaurer.';
export default function SettingsRecovery({
  data,
  config,
  unsaved,
  abandoned,
  native,
  busy,
  request,
  onRestore,
}: {
  data: Data;
  config: Data;
  unsaved: boolean;
  /** Grows each time the person gives up the entry. */
  abandoned: number;
  native: boolean;
  busy: boolean;
  request: (payload: Data) => Promise<Data>;
  onRestore: (values: Data) => void;
}) {
  const [copy, setCopy] = useState<EditingCopy | null>(null),
    [issue, setIssue] = useState(''),
    [diskStatus, setDiskStatus] = useState(''),
    [retry, setRetry] = useState(0),
    [ignored, setIgnored] = useState<string[]>([]),
    [closing, setClosing] = useState<{ path: string; id: string }[]>([]);
  const [diskError, setDiskError] = useState(false);
  const session = useRef({ id: crypto.randomUUID(), sequence: 0 }),
    lastValue = useRef(''),
    attempted = useRef(''),
    writing = useRef(false),
    restored = useRef(''),
    given = useRef(abandoned),
    mounted = useRef(true);
  const base = data.settings_base_sha256 as string | undefined,
    key = editingKey(data.path);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  useEffect(() => {
    session.current = { id: crypto.randomUUID(), sequence: 0 };
    restored.current = '';
    lastValue.current = '';
    attempted.current = '';
    setIgnored([]);
    try {
      const stored = readEditingCopy(preferencesStorage.getItem(key), data.project);
      // Saved: kept, it would come back as another configuration once the settings change again.
      const applied = stored && base && editingStatus(stored, data.project, base) === 'applied';
      if (applied) preferencesStorage.removeItem(key);
      setCopy(applied ? null : stored);
      setIssue('');
    } catch (e) {
      setIssue(errorMessage(e));
    }
  }, [key, base]);
  useEffect(() => {
    if (!unsaved || !base) {
      setIssue((current) => (current === EARLIER_COPY ? '' : current));
      return;
    }
    const encoded = JSON.stringify(editingValues(config));
    if (lastValue.current === base + encoded) return;
    try {
      const existing = readEditingCopy(preferencesStorage.getItem(key), data.project);
      // Do not replace a previous session silently; restore/dismiss it first.
      if (existing && existing.id !== session.current.id && editingStatus(existing, data.project, base) !== 'applied') {
        setIssue(EARLIER_COPY);
        return;
      }
      const next = makeEditingCopy(config, base, session.current.id, ++session.current.sequence);
      preferencesStorage.setItem(key, JSON.stringify(next));
      setCopy(next);
      setIssue('');
      setDiskStatus('');
      setDiskError(false);
      lastValue.current = base + encoded;
    } catch (e) {
      setIssue('Copie locale non enregistrée : ' + errorMessage(e));
    }
  }, [config, unsaved, base, key, retry]);
  useEffect(() => {
    if (
      !native ||
      !unsaved ||
      !copy ||
      busy ||
      writing.current ||
      closing.length > 0 ||
      copy.id !== session.current.id ||
      copy.base_sha256 !== base
    )
      return;
    const signature = copy.id + ':' + copy.sequence + ':' + retry;
    if (attempted.current === signature) return;
    const timer = setTimeout(() => {
      attempted.current = signature;
      writing.current = true;
      request({
        operation: 'save_settings_draft',
        path: data.path,
        id: copy.id,
        sequence: copy.sequence,
        base_sha256: copy.base_sha256,
        values: copy.values,
      })
        .then(() => {
          if (mounted.current) {
            setDiskStatus('Copie de récupération enregistrée dans le projet.');
            setDiskError(false);
            setIssue('');
          }
        })
        .catch((e) => {
          if (mounted.current) {
            setDiskStatus(
              'Copie conservée dans cette application ; écriture du fichier interrompue : ' + errorMessage(e),
            );
            setDiskError(true);
          }
        })
        .finally(() => {
          writing.current = false;
          // A copy given up while it was being written closes now.
          if (mounted.current) setClosing((values) => [...values]);
        });
    }, 700);
    return () => clearTimeout(timer);
  }, [copy, busy, unsaved, native, retry, base, data.path, closing]);
  // Given up: its own copy goes, and the one it was restored from. The copy of another session still waits.
  useEffect(() => {
    if (given.current === abandoned) return;
    given.current = abandoned;
    const ids = abandonedCopies(copy, session.current.id, restored.current);
    if (!ids.length) return;
    if (copy && ids.includes(copy.id)) {
      preferencesStorage.removeItem(key);
      setCopy(null);
    }
    session.current = { id: crypto.randomUUID(), sequence: 0 };
    restored.current = '';
    lastValue.current = '';
    setDiskStatus('');
    setDiskError(false);
    setIgnored((values) => [...values, ...ids]);
    if (native) setClosing((values) => [...values, ...ids.map((id) => ({ path: data.path, id }))]);
  }, [abandoned, copy, key, native, data.path]);
  useEffect(() => {
    const next = closing[0];
    if (!next || busy || writing.current) return;
    writing.current = true;
    request({ operation: 'dismiss_settings_draft', ...next })
      .catch((e) => {
        if (mounted.current) setIssue('Copie non écartée : ' + errorMessage(e));
      })
      .finally(() => {
        writing.current = false;
        if (mounted.current) setClosing((values) => values.slice(1));
      });
  }, [closing, busy, request]);
  const candidates = new Map<string, Data>((data.settings_drafts ?? []).map((row: Data) => [row.id, row]));
  if (copy && base && editingStatus(copy, data.project, base) !== 'applied')
    candidates.set(copy.id, { ...copy, status: editingStatus(copy, data.project, base) });
  const rows = [...candidates.values()].filter(
    (row) => !ignored.includes(row.id) && !(unsaved && row.id === session.current.id),
  );
  async function dismiss(row: Data) {
    if (busy) return;
    try {
      if (native) await request({ operation: 'dismiss_settings_draft', path: data.path, id: row.id });
      const stored = readEditingCopy(preferencesStorage.getItem(key), data.project);
      if (stored?.id === row.id) {
        preferencesStorage.removeItem(key);
        setCopy(null);
      }
      setIgnored((values) => [...values, row.id]);
      lastValue.current = '';
      setRetry((v) => v + 1);
    } catch (e) {
      setIssue('Copie non écartée : ' + errorMessage(e));
    }
  }
  function restore(row: Data) {
    if (busy || unsaved || row.status !== 'recoverable' || !base) return;
    try {
      const id = crypto.randomUUID(),
        next = makeEditingCopy({ ...data.project, ...row.values }, base, id, 1);
      preferencesStorage.setItem(key, JSON.stringify(next));
      session.current = { id, sequence: 1 };
      restored.current = row.id;
      lastValue.current = '';
      setCopy(next);
      setIgnored((values) => [...values, row.id]);
      setIssue('');
      onRestore(row.values);
    } catch (e) {
      setIssue('Restauration locale interrompue : ' + errorMessage(e));
    }
  }
  const waiting = issue === EARLIER_COPY;
  if (!base || (!unsaved && !issue && rows.length === 0)) return null;
  return (
    <section className="settings-recovery" aria-label="Récupération des réglages">
      {unsaved && (
        <p role="status">
          {(waiting ? issue : issue ? 'Copie locale à vérifier.' : '') ||
            diskStatus ||
            (native
              ? 'Copie locale conservée ; écriture dans le projet après la saisie.'
              : 'Copie de démonstration conservée dans ce navigateur.')}{' '}
          Les réglages ne sont pas encore appliqués au projet enregistré.
          {((issue && !waiting) || diskError) && (
            <button
              disabled={busy}
              onClick={() => {
                lastValue.current = '';
                setRetry((v) => v + 1);
              }}
            >
              Réessayer
            </button>
          )}
        </p>
      )}
      {issue && !waiting && <IssueNotice alert issue={operationIssue(issue)} />}
      {rows.map((row) => (
        <div key={row.id}>
          <strong>
            {row.status === 'recoverable'
              ? 'Réglages à récupérer'
              : row.status === 'conflict'
                ? 'Copie d’une autre configuration'
                : 'Copie illisible conservée'}
          </strong>
          <span>{row.saved_utc ? new Date(row.saved_utc).toLocaleString('fr-FR') : 'Copie à examiner'}</span>
          {row.status === 'recoverable' ? (
            <button disabled={busy || unsaved} onClick={() => restore(row)}>
              Restaurer les réglages
            </button>
          ) : (
            <details>
              <summary>Voir la copie conservée</summary>
              <p>Le projet ou le format a changé. Aucune restauration automatique.</p>
              <pre>{JSON.stringify(row.values ?? row.reason, null, 2)}</pre>
            </details>
          )}
          {row.status !== 'unreadable' && (
            <button disabled={busy} onClick={() => void dismiss(row)}>
              Écarter cette copie
            </button>
          )}
        </div>
      ))}
    </section>
  );
}
