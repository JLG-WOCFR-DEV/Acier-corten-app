import { useEffect, useRef, useState } from 'react';
import type { Schema } from 'effect';
import { ActionIcon } from './ActionIcon';
import { copyText } from './services/browserFiles';
import { saveDialog, type SaveOptions } from './services/desktopService';
import SupplierResponse from './SupplierResponse';
import type { Data } from './workbench/types';
import './workshopDelivery.css';
import { LiveNotice } from './LiveNotice';

export default function WorkshopDelivery({
  data,
  native,
  busy,
  unsaved,
  perform,
  save = saveDialog,
  copy = copyText,
}: {
  data: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  save?: (options: Schema.Schema.Type<typeof SaveOptions>) => Promise<string | null>;
  copy?: (text: string) => Promise<void>;
}) {
  const [pending, setPending] = useState(false),
    [issue, setIssue] = useState(''),
    [notice, setNotice] = useState('');
  const [recipient, setRecipient] = useState(''),
    [channel, setChannel] = useState('email');
  const alive = useRef(true),
    latest = useRef({ data, native, unsaved });
  const inFlight = useRef(false);
  latest.current = { data, native, unsaved };
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const rows: Data[] = data.workshop_exports?.entries ?? [];
  const job = rows.filter((r) => r.current && ['prepared', 'published'].includes(r.state)).at(-1);
  const delivery = data.workshop_delivery?.entries.find((r: Data) => r.export_id === job?.id);
  const reviewed = data.cutting_review?.status === 'accepted' && data.dossier_review?.status === 'accepted';
  const locked = !native || busy || pending || unsaved || !!data.pending_command || !!data.pending_save;
  const status =
    delivery?.state === 'sent_declared'
      ? 'Transmission déclarée'
      : job?.state === 'published'
        ? 'Fichier enregistré'
        : job
          ? 'Dossier prêt'
          : rows.length
            ? 'Dossier à repréparer'
            : 'À préparer';

  async function action(
    work: (flow: { base: Data; verify: () => void; adopt: (value: Data) => Data }) => Promise<void>,
  ) {
    if (locked || inFlight.current) return;
    inFlight.current = true;
    setPending(true);
    setIssue('');
    setNotice('');
    const path = data.path,
      contexts = new Set([data.journal_context_sha256]);
    const verify = () => {
      const current = latest.current;
      if (
        !alive.current ||
        current.data.path !== path ||
        !current.native ||
        current.unsaved ||
        !contexts.has(current.data.journal_context_sha256)
      )
        throw Error('Le projet a changé. Recommencez.');
    };
    const adopt = (value: Data) => {
      if (value?.project) contexts.add(value.journal_context_sha256);
      verify();
      return value;
    };
    try {
      await work({ base: data, verify, adopt });
    } catch (error) {
      if (alive.current) setIssue(error instanceof Error ? error.message : 'Action interrompue. Réessayez.');
    } finally {
      inFlight.current = false;
      if (alive.current) setPending(false);
    }
  }
  async function mutation(base: Data, payload: Data, adopt: (v: Data) => Data) {
    const result = await perform({ ...payload, path: base.path, expected_context: base.journal_context_sha256 });
    if (!result) throw Error('Action non terminée. Actualisez le dossier.');
    return adopt(result);
  }
  const prepare = () =>
    action(async (flow) => {
      if (!reviewed) return;
      let base = flow.base;
      const offer = await perform({ operation: 'inspect_workshop_preparation', path: base.path });
      flow.verify();
      if (!offer || offer.state !== 'ready')
        throw Error('Validez la découpe et le dossier avant de préparer les fichiers.');
      let frozen = [...(base.project.frozen_pieces ?? [])]
        .reverse()
        .find((r: Data) => r.approval_sha256 === offer.approval_sha256 && r.revision === offer.revision);
      if (!frozen) {
        base = await mutation(
          base,
          {
            operation: 'freeze_workshop_pieces',
            expected_revision: offer.revision,
            expected_approval_sha256: offer.approval_sha256,
          },
          flow.adopt,
        );
        frozen = base.project.frozen_pieces.at(-1);
      }
      await mutation(
        base,
        {
          operation: 'prepare_workshop_export',
          frozen_id: frozen.id,
          expected_manifest_sha256: frozen.manifest_sha256,
        },
        flow.adopt,
      );
    });
  const download = () =>
    action(async (flow) => {
      if (!job) return;
      const destination = await save({
        title: 'Télécharger le dossier atelier',
        defaultPath: 'Dossier-atelier.zip',
        filters: [{ name: 'Dossier ZIP', extensions: ['zip'] }],
      });
      if (!destination) return;
      flow.verify();
      const stillCurrent = latest.current.data.workshop_exports?.entries.find((r: Data) => r.id === job.id);
      if (!stillCurrent?.current || stillCurrent.record_sha256 !== job.record_sha256)
        throw Error('Le dossier a changé. Préparez-le à nouveau.');
      let base = flow.base,
        row = job;
      if (job.state === 'published') {
        const stored = base.project.workshop_exports.find((r: Data) => r.id === job.id);
        base = await mutation(
          base,
          {
            operation: 'prepare_workshop_export',
            frozen_id: stored.frozen_id,
            expected_manifest_sha256: stored.frozen_manifest_sha256,
          },
          flow.adopt,
        );
        row = base.workshop_exports.entries.at(-1);
      }
      await mutation(
        base,
        {
          operation: 'publish_workshop_export',
          export_id: row.id,
          expected_record_sha256: row.record_sha256,
          destination,
        },
        flow.adopt,
      );
    });
  const summary = () =>
    action(async (flow) => {
      if (!job) return;
      const result = await perform({
        operation: 'workshop_delivery_summary',
        path: data.path,
        export_id: job.id,
        expected_archive_sha256: job.archive_sha256,
      });
      flow.verify();
      if (!result || result.export_id !== job.id || result.archive_sha256 !== job.archive_sha256)
        throw Error('Résumé non confirmé. Actualisez le dossier.');
      try {
        await copy(result.text);
      } catch {
        throw Error('Copie non confirmée. Réessayez.');
      }
      flow.verify();
      setNotice('Résumé copié.');
    });
  const declare = () =>
    action(async (flow) => {
      if (!job || job.state !== 'published' || !recipient.trim()) return;
      await mutation(
        flow.base,
        {
          operation: 'declare_workshop_sent',
          export_id: job.id,
          expected_record_sha256: job.record_sha256,
          expected_archive_sha256: job.archive_sha256,
          recipient: recipient.trim(),
          channel,
        },
        flow.adopt,
      );
    });
  const replies: Data[] = (data.supplier_responses?.entries ?? []).filter(
    (r: Data) => r.transmission_id === delivery?.declaration?.id,
  );
  const recordReply = async (fields: Data) => {
    let saved = false;
    await action(async (flow) => {
      const declaration = delivery?.declaration;
      if (!declaration) return;
      await mutation(
        flow.base,
        {
          operation: 'record_supplier_response',
          transmission_id: declaration.id,
          expected_archive_sha256: declaration.archive_sha256,
          ...fields,
        },
        flow.adopt,
      );
      saved = true;
    });
    return saved;
  };
  const applyRules = (responseId: string, confirmedBy: string) =>
    action(async (flow) => {
      const profile = await perform({ operation: 'load_workshop_profile', path: flow.base.path });
      flow.verify();
      if (!profile?.etag) throw Error('Profil atelier illisible. Actualisez le dossier.');
      const result = await perform({
        operation: 'apply_supplier_rules',
        path: flow.base.path,
        expected_context: flow.base.journal_context_sha256,
        response_id: responseId,
        expected_profile_sha256: profile.etag,
        confirmed_by: confirmedBy,
      });
      if (!result?.project_snapshot) throw Error('Report non confirmé. Actualisez le dossier.');
      flow.adopt(result.project_snapshot);
      setNotice('Règles reportées au profil atelier. Relancez l’analyse.');
    });
  return (
    <section className="workshop-delivery" aria-labelledby="delivery-title">
      <div className="delivery-heading">
        <h2 id="delivery-title">Votre dossier</h2>
        <span className="badge neutral" role="status">
          {status}
        </span>
      </div>
      <div className="delivery-actions">
        <button type="button" disabled={locked || !reviewed} onClick={() => void prepare()}>
          <ActionIcon name="create" />
          Préparer le dossier
        </button>
        <button type="button" disabled={locked || !job} onClick={() => void download()}>
          <ActionIcon name="download" />
          Télécharger
        </button>
      </div>
      {!reviewed && !job && <p className="helper">Validez la découpe et le dossier.</p>}
      {unsaved && <p role="status">Enregistrez vos saisies avant de préparer le dossier.</p>}
      {job && (
        <details>
          <summary>Résumé et transmission</summary>
          <button type="button" disabled={locked} onClick={() => void summary()}>
            <ActionIcon name="copy" />
            Copier le résumé
          </button>
          {delivery?.declaration ? (
            <>
              <p>
                Transmission déclarée à {delivery.declaration.recipient}.
                {replies.length === 0 && ' Réception et accord atelier à confirmer.'}
              </p>
              <SupplierResponse replies={replies} locked={locked} record={recordReply} apply={applyRules} />
            </>
          ) : job.state === 'published' ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void declare();
              }}
              className="delivery-declaration"
            >
              <label>
                Destinataire
                <input
                  value={recipient}
                  maxLength={240}
                  required
                  disabled={locked}
                  onChange={(e) => setRecipient(e.target.value)}
                  placeholder="Atelier ou contact"
                />
              </label>
              <label>
                Moyen
                <select value={channel} disabled={locked} onChange={(e) => setChannel(e.target.value)}>
                  <option value="email">Courriel</option>
                  <option value="manual">Autre moyen</option>
                </select>
              </label>
              <button type="submit" disabled={locked || !recipient.trim()}>
                <ActionIcon name="check" />
                Je l’ai transmis
              </button>
              <p className="helper">À utiliser après votre envoi. Réception et accord atelier restent à confirmer.</p>
            </form>
          ) : (
            <p className="helper">Téléchargez le fichier avant de déclarer sa transmission.</p>
          )}
        </details>
      )}
      {rows.length > 0 && (
        <details>
          <summary>Préparations précédentes</summary>
          <ul>
            {rows.slice(-5).map((r) => (
              <li key={r.id}>
                {r.revision} —{' '}
                {r.current
                  ? r.state === 'published'
                    ? 'Fichier enregistré'
                    : 'Dossier prêt'
                  : r.state === 'cancelled'
                    ? 'Préparation arrêtée'
                    : 'Copie conservée'}
                {r.destination && <span className="delivery-path">{r.destination}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
      {issue && <p role="alert">{issue}</p>}
      <LiveNotice>{notice}</LiveNotice>
    </section>
  );
}
