import { useId, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import CouponPhotos, { type PickPhoto } from './CouponPhotos';
import { EMPTY_ENTRY, readEntries, type CouponEntries, type CouponEntry } from './couponForm';
import {
  couponSeries,
  type CouponPhotoData,
  type CouponProfileProposalData,
  type CouponRecordData,
  type TrialCouponData,
} from './services/contracts/trialCoupon';
import { saveDialog, type SaveOptions } from './services/desktopService';
import { decimals, number } from './workbench/display';
import type { Data } from './workbench/types';
import './trialCoupon.css';

type SeriesKey = (typeof couponSeries)[number];
type Step = 'wide' | 'narrow';
const SERIES: Record<SeriesKey, string> = {
  bridges: 'Ponts',
  necks: 'Cols',
  slots: 'Fentes',
  tips: 'Pointes',
  radii: 'Rayons d’angle',
  density: 'Fenêtres de densité',
  bamboo: 'Attaches de bambou à taille réelle',
};
const STEPS: Record<Step, string> = {
  wide: 'Large, de la moitié à une fois et demie',
  narrow: 'Serré, de −20 à +20 %',
};
const today = () => new Date().toISOString().slice(0, 10);
const day = (value: string) => value.slice(0, 10).split('-').reverse().join('/');
const quantity = (value: number, unit: string) => `${number(value, 5)}${unit === '°' ? '°' : ` ${unit}`}`;

function readingGroups(coupon: CouponRecordData) {
  const groups: { key: string; title: string; specimens: CouponRecordData['specimens'] }[] = [];
  const assigned = new Set<string>();
  const refs = coupon.specimens.filter((row) => row.piece === 'references');
  if (refs.length) {
    for (const row of refs) assigned.add(row.id);
    groups.push({ key: 'references', title: 'Références', specimens: refs });
  }
  for (const s of coupon.series ?? []) {
    const members = coupon.specimens.filter((row) => !assigned.has(row.id) && row.id.startsWith(s.code));
    if (members.length) {
      for (const row of members) assigned.add(row.id);
      groups.push({ key: s.key, title: `${s.code} · ${s.title}`, specimens: members });
    }
  }
  const rest = coupon.specimens.filter((row) => !assigned.has(row.id));
  if (rest.length) groups.push({ key: 'other', title: 'Éprouvettes', specimens: rest });
  return groups;
}

function Reading({
  coupon,
  disabled,
  record,
}: {
  coupon: CouponRecordData;
  disabled: boolean;
  record: (reading: Data) => Promise<boolean>;
}) {
  const groups = readingGroups(coupon);
  const [stepIndex, setStepIndex] = useState(0),
    [showAll, setShowAll] = useState(false),
    [date, setDate] = useState(today),
    [person, setPerson] = useState(''),
    [instrument, setInstrument] = useState(''),
    [entries, setEntries] = useState<CouponEntries>({}),
    [issue, setIssue] = useState('');
  const currentGroup = groups[Math.min(stepIndex, Math.max(0, groups.length - 1))];
  const visibleSpecimens = showAll || !currentGroup ? coupon.specimens : currentGroup.specimens;
  const filledIn = (specimens: CouponRecordData['specimens']) =>
    specimens.filter((row) => {
      const e = entries[row.id];
      return e && (e.value.trim() || e.uncertainty.trim() || e.observation.trim());
    }).length;
  const edit = (id: string, change: Partial<CouponEntry>) =>
    setEntries((held) => ({ ...held, [id]: { ...EMPTY_ENTRY, ...held[id], ...change } }));
  async function submit() {
    const read = readEntries(coupon.specimens, entries);
    setIssue(read.issue);
    if (read.issue) return;
    const saved = await record({
      measured_on: date,
      person: person.trim(),
      instrument: instrument.trim(),
      rows: read.rows,
    });
    if (saved) setEntries({});
    else setIssue('Relevé non enregistré. Votre saisie est conservée.');
  }
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <div className="coupon-reading-head">
        <label>
          Mesuré le
          <input type="date" value={date} max={today()} required onChange={(e) => setDate(e.target.value)} />
        </label>
        <label>
          Mesuré par
          <input value={person} maxLength={120} required onChange={(e) => setPerson(e.target.value)} />
        </label>
        <label>
          Instrument
          <input value={instrument} maxLength={160} required onChange={(e) => setInstrument(e.target.value)} />
        </label>
      </div>
      {groups.length > 1 && (
        <div className="coupon-step-bar" role="group" aria-label="Saisie série par série">
          {groups.map((group, idx) => (
            <button
              key={group.key}
              type="button"
              aria-pressed={!showAll && stepIndex === idx}
              onClick={() => {
                setShowAll(false);
                setStepIndex(idx);
              }}
            >
              {group.title} ({filledIn(group.specimens)}/{group.specimens.length})
            </button>
          ))}
          <button type="button" aria-pressed={showAll} onClick={() => setShowAll((v) => !v)}>
            {showAll ? 'Série par série' : 'Tout afficher'}
          </button>
        </div>
      )}
      <div className="coupon-table">
        <table>
          <caption>
            {showAll || !currentGroup
              ? 'Laissez vides les éprouvettes non mesurées. Notez aussi celles qui ont cassé ou voilé.'
              : `Série en cours : ${currentGroup.title}. Saisissez chaque cote puis passez à la série suivante.`}
          </caption>
          <thead>
            <tr>
              <th scope="col">Repère</th>
              <th scope="col">Nominal</th>
              <th scope="col">Mesuré</th>
              <th scope="col">Incertitude ±</th>
              <th scope="col">Observation</th>
            </tr>
          </thead>
          <tbody>
            {visibleSpecimens.map((row) => {
              const entry = entries[row.id] ?? EMPTY_ENTRY;
              return (
                <tr key={row.id}>
                  <th scope="row">
                    {row.id}
                    <small>{row.quantity}</small>
                  </th>
                  <td>{quantity(row.nominal, row.unit)}</td>
                  <td>
                    <input
                      inputMode="decimal"
                      aria-label={`${row.id}, mesuré en ${row.unit}`}
                      value={entry.value}
                      onChange={(e) => edit(row.id, { value: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      inputMode="decimal"
                      aria-label={`${row.id}, incertitude en ${row.unit}`}
                      value={entry.uncertainty}
                      onChange={(e) => edit(row.id, { uncertainty: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      aria-label={`${row.id}, observation`}
                      maxLength={500}
                      value={entry.observation}
                      onChange={(e) => edit(row.id, { observation: e.target.value })}
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {groups.length > 1 && !showAll && (
        <div className="coupon-step-nav">
          <button type="button" disabled={stepIndex <= 0} onClick={() => setStepIndex((i) => Math.max(0, i - 1))}>
            Série précédente
          </button>
          <button
            type="button"
            disabled={stepIndex >= groups.length - 1}
            onClick={() => setStepIndex((i) => Math.min(groups.length - 1, i + 1))}
          >
            Série suivante
          </button>
        </div>
      )}
      {issue && <p role="alert">{issue}</p>}
      <button type="submit" disabled={disabled}>
        <ActionIcon name="save" />
        Ajouter ce relevé
      </button>
    </form>
  );
}

/** Dated workshop-profile update proposal derived from complete coupon series; nothing changes until validated. */
function CouponCalibration({
  path,
  coupon,
  disabled,
  perform,
}: {
  path: string;
  coupon: CouponRecordData;
  disabled: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [proposal, setProposal] = useState<CouponProfileProposalData | null>(null),
    [selected, setSelected] = useState<string[]>([]),
    [confirmedBy, setConfirmedBy] = useState(''),
    [issue, setIssue] = useState(''),
    [done, setDone] = useState('');

  async function inspect() {
    setIssue('');
    setDone('');
    const answer = await perform({
      operation: 'propose_coupon_profile_update',
      path,
      coupon_id: coupon.id,
      expected_archive_sha256: coupon.archive_sha256,
    });
    if (!answer) {
      setIssue('Impossible d’analyser les relevés de ce coupon.');
      return;
    }
    const next = answer as CouponProfileProposalData;
    setProposal(next);
    setSelected(next.proposals.map((item) => item.rule_key));
  }

  async function apply() {
    if (!proposal) return;
    setIssue('');
    setDone('');
    if (!selected.length) {
      setIssue('Cochez au moins une règle à reporter dans le profil atelier.');
      return;
    }
    if (!confirmedBy.trim()) {
      setIssue('Indiquez la personne qui valide cette mise à jour du profil atelier.');
      return;
    }
    const answer = await perform({
      operation: 'apply_coupon_profile_update',
      path,
      coupon_id: coupon.id,
      expected_archive_sha256: coupon.archive_sha256,
      expected_profile_etag: proposal.profile_etag,
      rule_keys: selected,
      confirmed_by: confirmedBy.trim(),
    });
    if (!answer) {
      setIssue('Mise à jour du profil atelier refusée. Actualisez la proposition.');
      return;
    }
    setDone('Profil atelier mis à jour pour cette tôle. Réanalysez le panneau pour appliquer les nouveaux seuils.');
    setProposal(null);
  }

  if (!coupon.readings.length) return null;
  return (
    <div className="coupon-calibration">
      <button type="button" disabled={disabled} onClick={() => void inspect()}>
        Proposer une mise à jour du profil atelier
      </button>
      {issue && <p role="alert">{issue}</p>}
      {done && <p role="status">{done}</p>}
      {proposal && (
        <div>
          {proposal.reference_warnings.map((warning) => (
            <p key={warning} role="alert">
              {warning}
            </p>
          ))}
          <ul className="helper">
            {proposal.series_status.map((row) => (
              <li key={row.key}>
                <strong>
                  {row.code} · {row.title}
                </strong>{' '}
                ({row.measured_count}/{row.total_count}) — {row.reason}
              </li>
            ))}
          </ul>
          {proposal.proposals.length > 0 ? (
            <div className="coupon-calibration-apply">
              <fieldset disabled={disabled}>
                <legend>Règles datées proposées (validation explicite requise)</legend>
                {proposal.proposals.map((item) => (
                  <label key={item.rule_key} className="coupon-calibration-option">
                    <input
                      type="checkbox"
                      checked={selected.includes(item.rule_key)}
                      onChange={(e) =>
                        setSelected((held) =>
                          e.target.checked ? [...held, item.rule_key] : held.filter((key) => key !== item.rule_key),
                        )
                      }
                    />
                    <span>
                      <strong>{item.rule_label}</strong> : {quantity(item.value, item.unit)} (±{' '}
                      {number(item.uncertainty, 3)} {item.unit}) · mesuré le {day(item.measured_on)} par {item.person}
                      {item.current_value ? ` · actuel : ${item.current_value}` : ''}
                    </span>
                  </label>
                ))}
              </fieldset>
              <label>
                Validé par
                <input
                  value={confirmedBy}
                  maxLength={120}
                  placeholder="Nom du référent atelier"
                  onChange={(e) => setConfirmedBy(e.target.value)}
                />
              </label>
              <button type="button" disabled={disabled || !selected.length} onClick={() => void apply()}>
                <ActionIcon name="save" />
                Valider et mettre à jour le profil
              </button>
            </div>
          ) : (
            <p className="helper">
              Aucune règle proposée : complétez toutes les éprouvettes d’au moins une série de calibration.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** What earlier readings found, beside the nominal size. A gap within the doubt is not called a gap. */
function Readings({ coupon }: { coupon: CouponRecordData }) {
  const specimens = new Map(coupon.specimens.map((row) => [row.id, row]));
  return coupon.readings.map((reading) => (
    <div className="coupon-table" key={reading.recorded_utc}>
      <table>
        <caption>
          Relevé du {day(reading.measured_on)}, {reading.person}, {reading.instrument}
        </caption>
        <thead>
          <tr>
            <th scope="col">Repère</th>
            <th scope="col">Nominal</th>
            <th scope="col">Mesuré</th>
            <th scope="col">Écart</th>
            <th scope="col">Observation</th>
          </tr>
        </thead>
        <tbody>
          {reading.rows.map((row) => {
            const { nominal, unit } = specimens.get(row.id)!;
            const gap = row.value === null ? null : row.value - nominal;
            return (
              <tr key={row.id}>
                <th scope="row">{row.id}</th>
                <td>{quantity(nominal, unit)}</td>
                <td>
                  {row.value === null ? 'non mesuré' : `${quantity(row.value, unit)} ± ${number(row.uncertainty!, 3)}`}
                </td>
                <td>
                  {gap === null
                    ? ''
                    : Math.abs(gap) <= row.uncertainty!
                      ? 'dans l’incertitude'
                      : `${gap > 0 ? '+' : '−'}${decimals(Math.abs(gap), 2)}`}
                </td>
                <td>{row.observation}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  ));
}

/** Trial coupon for the workshop: graded specimens around each threshold, then what was measured on them. */
export default function TrialCoupon({
  path,
  revision,
  coupons,
  photos = [],
  busy,
  unsaved,
  perform,
  save = saveDialog,
  pick,
}: {
  path: string;
  revision: string | null;
  coupons: readonly CouponRecordData[];
  photos?: readonly CouponPhotoData[];
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  save?: (options: typeof SaveOptions.Type) => Promise<string | null>;
  pick?: PickPhoto;
}) {
  const [series, setSeries] = useState<SeriesKey[]>([...couponSeries]),
    [step, setStep] = useState<Step>('wide'),
    [plan, setPlan] = useState<TrialCouponData | null>(null),
    [issue, setIssue] = useState('');
  const stepId = useId();
  const locked = busy || unsaved || !revision;
  const shown = plan?.revision === revision ? plan : null;
  function choose(next: SeriesKey[], nextStep = step) {
    setSeries(couponSeries.filter((key) => next.includes(key)));
    setStep(nextStep);
    setPlan(null);
  }
  async function prepare() {
    setIssue('');
    const answer = await perform({
      operation: 'prepare_trial_coupon',
      path,
      choices: { series, step },
      expected_revision: revision,
    });
    if (answer) setPlan(answer as TrialCouponData);
    else setIssue('Coupon non préparé. Réessayez.');
  }
  async function keep() {
    setIssue('');
    try {
      const destination = await save({
        title: 'Enregistrer le coupon d’essai',
        defaultPath: 'Coupon-essai.zip',
        filters: [{ name: 'Dossier ZIP', extensions: ['zip'] }],
      });
      if (!destination) return;
      const answer = await perform({
        operation: 'export_trial_coupon',
        path,
        destination,
        choices: shown!.choices,
        expected_revision: revision,
      });
      if (!answer) setIssue('Coupon non enregistré. Réessayez avec un autre nom de fichier.');
    } catch {
      setIssue('Choix du fichier interrompu. Réessayez.');
    }
  }
  return (
    <section className="trial-coupon" aria-labelledby="coupon-title">
      <h2 id="coupon-title">Coupon d’essai</h2>
      <p className="helper">
        De petites pièces à découper avant le panneau, avec des tailles de part et d’autre de chaque repère. L’atelier
        juge le résultat ; le coupon ne valide aucune règle à lui seul.
      </p>
      <fieldset disabled={busy}>
        <legend>Séries à essayer</legend>
        <div className="coupon-series">
          {couponSeries.map((key) => (
            <label key={key}>
              <input
                type="checkbox"
                checked={series.includes(key)}
                onChange={(e) => choose(e.target.checked ? [...series, key] : series.filter((held) => held !== key))}
              />
              {SERIES[key]}
            </label>
          ))}
        </div>
        <label htmlFor={stepId}>Écart autour du repère</label>
        <select id={stepId} value={step} onChange={(e) => choose(series, e.target.value as Step)}>
          {(Object.keys(STEPS) as Step[]).map((key) => (
            <option key={key} value={key}>
              {STEPS[key]}
            </option>
          ))}
        </select>
      </fieldset>
      <button type="button" disabled={locked || !series.length} onClick={() => void prepare()}>
        <ActionIcon name="create" />
        Préparer le coupon
      </button>
      {unsaved && <p className="helper">Enregistrez et analysez le panneau pour préparer un coupon.</p>}
      {issue && <p role="alert">{issue}</p>}
      {shown && (
        <div>
          <div className="coupon-table">
            <table>
              <caption>Repères et tailles proposées</caption>
              <thead>
                <tr>
                  <th scope="col">Série</th>
                  <th scope="col">Repère</th>
                  <th scope="col">Tailles</th>
                </tr>
              </thead>
              <tbody>
                {shown.series.map((row) => (
                  <tr key={row.key}>
                    <th scope="row">
                      {row.code} · {row.title}
                    </th>
                    <td>
                      {quantity(row.threshold, row.unit)}
                      <small>{row.rule.label}</small>
                    </td>
                    <td>
                      {shown.specimens
                        .filter((specimen) => specimen.id.startsWith(row.code))
                        .map((specimen) => number(specimen.nominal, 5))
                        .join(' · ')}{' '}
                      {row.unit}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {shown.omitted.map((row) => (
            <p key={row.nominal} className="helper">
              {SERIES[row.series]}, {quantity(row.nominal, row.unit)} : {row.reason}
            </p>
          ))}
          <p>
            {shown.pieces.length} pièces séparées,{' '}
            {decimals(
              shown.pieces.reduce((sum, p) => sum + p.mass_kg, 0),
              1,
            )}{' '}
            kg de métal. La pièce de référence sert à mesurer l’échelle et le trait de coupe.
          </p>
          <details open>
            <summary>Planche du coupon</summary>
            <div className="coupon-sheet">
              <img
                src={`data:image/svg+xml;utf8,${encodeURIComponent(shown.sheet_svg)}`}
                alt={`Planche du coupon : ${shown.pieces.map((p) => p.title.toLowerCase()).join(', ')}.`}
              />
            </div>
          </details>
          <ul className="helper">
            {shown.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
          <button type="button" disabled={locked} onClick={() => void keep()}>
            <ActionIcon name="download" />
            Enregistrer le coupon (ZIP)
          </button>
          <p className="helper">
            Le ZIP contient un DXF par pièce, la planche, le tableau de relevé vierge et l’inventaire.
          </p>
        </div>
      )}
      {coupons.length > 0 && <h3>Coupons enregistrés</h3>}
      {[...coupons].reverse().map((coupon) => (
        <details key={coupon.id} className="coupon-kept">
          <summary>
            {coupon.archive_name}, {day(coupon.created_utc)} ·{' '}
            {coupon.readings.length ? `${coupon.readings.length} relevé(s)` : 'à mesurer'}
          </summary>
          <p className="helper">
            {coupon.scope.grade ?? 'Nuance non déclarée'}, {number(coupon.scope.thickness_mm)} mm.{' '}
            {coupon.revision_id === revision
              ? 'Préparé pour la version actuelle du panneau.'
              : 'Préparé pour une version précédente du panneau.'}{' '}
            Les mesures valent pour cette tôle et ce réglage de coupe seulement.
          </p>
          <Readings coupon={coupon} />
          <CouponCalibration path={path} coupon={coupon} disabled={busy || unsaved} perform={perform} />
          <Reading
            coupon={coupon}
            disabled={busy || unsaved}
            record={async (reading) =>
              !!(await perform({
                operation: 'record_coupon_reading',
                path,
                coupon_id: coupon.id,
                expected_archive_sha256: coupon.archive_sha256,
                reading,
              }))
            }
          />
          <CouponPhotos
            path={path}
            coupon={coupon}
            photos={photos}
            busy={busy}
            unsaved={unsaved}
            perform={perform}
            pick={pick}
          />
        </details>
      ))}
    </section>
  );
}
