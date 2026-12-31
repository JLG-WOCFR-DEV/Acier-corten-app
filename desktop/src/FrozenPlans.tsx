import { useEffect, useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { saveDialog, type SaveOptions } from './services/desktopService';
import type { Schema } from 'effect';
import type { Data } from './workbench/types';
import type { FrozenPiecesReference } from './services/contracts/frozenPieces';
import './frozenPlans.css';
import { LiveNotice } from './LiveNotice';

type Reference = typeof FrozenPiecesReference.Type;
export default function FrozenPlans({
  data,
  native,
  busy,
  unsaved,
  perform,
  save = saveDialog,
}: {
  data: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  save?: (options: Schema.Schema.Type<typeof SaveOptions>) => Promise<string | null>;
}) {
  const refs: readonly Reference[] = data.project.frozen_pieces ?? [];
  const [selected, setSelected] = useState(refs.at(-1)?.id ?? '');
  const [pending, setPending] = useState(false);
  const [issue, setIssue] = useState('');
  const [notice, setNotice] = useState('');
  const latest = useRef({ data, unsaved, native });
  latest.current = { data, unsaved, native };
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    if (!refs.some((ref) => ref.id === selected)) setSelected(refs.at(-1)?.id ?? '');
  }, [refs, selected]);
  const chosen = refs.find((ref) => ref.id === selected);
  const locked = !native || busy || pending || unsaved;
  const reviewed = data.cutting_review?.status === 'accepted' && data.dossier_review?.status === 'accepted';
  async function freeze() {
    if (locked || !reviewed) return;
    const path = data.path,
      context = data.journal_context_sha256;
    setPending(true);
    setIssue('');
    setNotice('');
    try {
      const offer = await perform({ operation: 'inspect_workshop_preparation', path });
      if (!alive.current) return;
      if (
        latest.current.data.path !== path ||
        latest.current.data.journal_context_sha256 !== context ||
        latest.current.unsaved ||
        !latest.current.native
      )
        throw Error('Le projet a changé. Recommencez.');
      if (!offer || offer.state !== 'ready')
        throw Error(offer?.reason ?? 'Terminez les deux revues avant d’enregistrer cette version.');
      const result = await perform({
        operation: 'freeze_workshop_pieces',
        path,
        expected_revision: offer.revision,
        expected_approval_sha256: offer.approval_sha256,
      });
      if (!alive.current) return;
      if (!result) throw Error('Les pièces n’ont pas été préparées. Actualisez le projet.');
      setSelected(result.project.frozen_pieces.at(-1).id);
      setNotice('Version enregistrée.');
    } catch (error) {
      if (alive.current) setIssue(error instanceof Error ? error.message : 'Préparation interrompue.');
    } finally {
      if (alive.current) setPending(false);
    }
  }
  async function pdf() {
    if (locked || !chosen) return;
    const path = data.path,
      ref = chosen;
    setPending(true);
    setIssue('');
    setNotice('');
    try {
      const destination = await save({
        title: 'Enregistrer le plan coté',
        defaultPath: 'Plan-panneaux.pdf',
        filters: [{ name: 'Plan PDF', extensions: ['pdf'] }],
      });
      if (!alive.current || !destination) return;
      const current = latest.current.data.project.frozen_pieces?.find((value: Reference) => value.id === ref.id);
      if (
        latest.current.data.path !== path ||
        latest.current.unsaved ||
        !latest.current.native ||
        current?.manifest_sha256 !== ref.manifest_sha256
      )
        throw Error('Le projet a changé. Recommencez.');
      const result = await perform({
        operation: 'export_frozen_plan',
        directory: `${path}/${ref.directory}`,
        expected_manifest_sha256: ref.manifest_sha256,
        destination,
      });
      if (!alive.current) return;
      if (!result) throw Error('Le plan n’a pas été enregistré. Vérifiez la destination.');
      setNotice(`Plan enregistré : ${result.pages} page(s).`);
    } catch (error) {
      if (alive.current) setIssue(error instanceof Error ? error.message : 'Enregistrement interrompu.');
    } finally {
      if (alive.current) setPending(false);
    }
  }
  return (
    <section className="frozen-plans" aria-labelledby="frozen-plans-title">
      <h2 id="frozen-plans-title">Plans cotés</h2>
      <p>Une page par panneau, avec face et verso.</p>
      <div className="frozen-plan-actions">
        <button type="button" disabled={locked || !reviewed} onClick={() => void freeze()}>
          <ActionIcon name="save" />
          Enregistrer une version
        </button>
        {refs.length > 0 && (
          <label>
            Version choisie
            <select disabled={locked} value={selected} onChange={(e) => setSelected(e.target.value)}>
              {refs.map((ref, index) => (
                <option key={ref.id} value={ref.id}>
                  Version {index + 1} - {new Date(ref.created_utc).toLocaleDateString('fr-FR')}
                </option>
              ))}
            </select>
          </label>
        )}
        <button type="button" disabled={locked || !chosen} onClick={() => void pdf()}>
          <ActionIcon name="download" />
          Plan PDF
        </button>
      </div>
      {!reviewed && !refs.length && <p className="helper">Terminez les deux revues pour enregistrer une version.</p>}
      {unsaved && <p role="status">Enregistrez vos saisies avant de préparer le plan.</p>}
      {refs.length > 0 && (
        <details>
          <summary>Repères du plan</summary>
          <p>
            Le plan reprend la version choisie. Les vues sont à plat ; la vue 3D ne remplace pas un développé de pliage.
          </p>
          {chosen && <p>Révision : {chosen.revision}</p>}
        </details>
      )}
      {issue && <p role="alert">{issue}</p>}
      <LiveNotice>{notice}</LiveNotice>
    </section>
  );
}
