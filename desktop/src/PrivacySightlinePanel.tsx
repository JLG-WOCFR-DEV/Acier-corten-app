import { useEffect, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import {
  declaredPost,
  INSTALLATION_FIELDS,
  leaks,
  LIMIT_RANGES,
  limitText,
  MAX_SITUATIONS,
  type Measurement,
  type Need,
  NEED_FIELDS,
  type NeedField,
  needProblem,
  percent,
  sameNeed,
  type Situation,
  situationFrom,
  startingNeed,
  VERDICTS,
  WIDTH_RANGE,
  worstPlace,
} from './privacyNeed';
import PrivacyVariants from './PrivacyVariants';
import { unheld } from './densification.ts';
import { SIGHTLINE_PRESETS } from './situation';
import type { ReadonlyZone } from './protectedZones';
import type { Data } from './workbench/types';

type Props = {
  path: string;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  dirty: boolean;
  gapMm: number;
  /** Holds the post declared when the series was composed. */
  project?: Parameters<typeof declaredPost>[0];
  /** The need and its measurement recorded in the project (snapshot.privacy_measurement), current or stale. */
  recorded?: Measurement | null;
  /** Holds what is typed until it is measured, while another screen is shown. */
  kept?: { need?: Need };
  /** The panel on screen, the one the zones protected in this session belong to. */
  panel?: number;
  protectedZones?: readonly ReadonlyZone[];
  perform: (payload: Data) => Promise<Data | undefined>;
};

type NumberProps = {
  label: string;
  value: number | null;
  range: { min: number; max: number; step: number };
  empty?: string;
  onChange: (value: number) => void;
};
function NumberInput({ label, value, range, empty, onChange }: NumberProps) {
  return (
    <label className="field">
      <span>{label}</span>
      <input
        type="number"
        {...range}
        placeholder={empty}
        value={value !== null && Number.isFinite(value) ? value : ''}
        onChange={(event) => onChange(event.target.valueAsNumber)}
      />
    </label>
  );
}

function Measured({ recorded }: { recorded: Measurement }) {
  const { situations, least_favourable: least } = recorded,
    joints = situations.filter((row) => row.breakdown.through_gap >= 0.0005);
  return (
    <section
      className="privacy-measured"
      aria-label="Dernière mesure du vis-à-vis"
      data-privacy-recorded={recorded.current ? 'current' : 'stale'}
      data-privacy-verdict={recorded.current ? recorded.verdict : 'stale'}
    >
      <p role="status">
        <strong>{recorded.current ? VERDICTS[recorded.verdict] : 'Mesure périmée'}.</strong>{' '}
        {recorded.current
          ? recorded.verdict === 'undefined'
            ? 'Indiquez une limite dans une situation pour que la fiche de décision puisse conclure.'
            : 'Cette mesure vaut pour la révision active et alimente la fiche de décision.'
          : recorded.stale_reason}
      </p>
      <table>
        <caption>Mesuré le {new Date(recorded.measured_utc).toLocaleString('fr-FR')}</caption>
        <thead>
          <tr>
            <th scope="col">Situation</th>
            <th scope="col">Cible visible</th>
            <th scope="col">Besoin</th>
          </tr>
        </thead>
        <tbody>
          {situations.map((row, index) => (
            <tr key={row.name} data-verdict={row.verdict}>
              <th scope="row">
                {row.name}
                {situations.length > 1 && index === least && <small>La moins favorable</small>}
                {row.walk_mm > 0 && <small>{worstPlace(row)}</small>}
              </th>
              <td>
                <strong>{percent(row.visible_fraction)}</strong>
                <small>{leaks(row) || 'entièrement masquée'}</small>
              </td>
              <td>
                {limitText(row.limit)}
                {row.limit && <small>{VERDICTS[row.verdict]}</small>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {joints.length > 0 && (
        <p>
          Les joints ouverts laissent voir la cible dans{' '}
          {joints.length === 1 ? 'une situation' : `${joints.length} situations`} (
          {joints.map((row) => row.name).join(', ')}). Un poteau aussi large que le joint les ferme.
        </p>
      )}
      <p>
        Surfaces calculées exactement sur le dessin, épaisseur comprise. Ni végétation, ni reflets, ni éclairage ne sont
        pris en compte.
      </p>
    </section>
  );
}

function SituationFields({
  value,
  removable,
  onChange,
  onRemove,
}: {
  value: Situation;
  removable: boolean;
  onChange: (value: Situation) => void;
  onRemove: () => void;
}) {
  const { limit } = value;
  const set = (next: Partial<Situation>) => onChange({ ...value, ...next } as Situation);
  const number = (key: NeedField) => (
    <NumberInput
      key={key}
      label={NEED_FIELDS[key].label}
      range={NEED_FIELDS[key]}
      value={value[key]}
      onChange={(next) => set({ [key]: next })}
    />
  );
  return (
    <fieldset className="privacy-situation">
      <legend className="sr-only">{value.name || 'Situation sans nom'}</legend>
      <div className="privacy-name">
        <label className="field">
          <span>Situation</span>
          <input
            type="text"
            maxLength={80}
            value={value.name}
            onChange={(event) => set({ name: event.target.value })}
          />
        </label>
        {removable && <IconButton label={`Retirer « ${value.name} »`} icon="remove" onClick={onRemove} />}
      </div>
      <div className="privacy-limit">
        <label className="field">
          <span>Part visible acceptée</span>
          <select
            value={limit?.sense ?? 'none'}
            onChange={(event) => {
              const sense = event.target.value;
              set({
                limit:
                  sense === 'at_most' || sense === 'at_least'
                    ? { visible_percent: NaN, tolerance_points: 0, ...limit, sense }
                    : null,
              });
            }}
          >
            <option value="none">Aucune limite</option>
            <option value="at_most">Au plus</option>
            <option value="at_least">Au moins</option>
          </select>
        </label>
        {limit && (
          <>
            <NumberInput
              label="% de la cible"
              range={LIMIT_RANGES.visible_percent}
              value={limit.visible_percent}
              onChange={(visible_percent) => set({ limit: { ...limit, visible_percent } })}
            />
            <NumberInput
              label="Tolérance (± points)"
              range={LIMIT_RANGES.tolerance_points}
              value={limit.tolerance_points}
              onChange={(tolerance_points) => set({ limit: { ...limit, tolerance_points } })}
            />
          </>
        )}
      </div>
      <details>
        <summary>Position des yeux et de la cible</summary>
        <div className="form-pair">
          {number('observer_distance_mm')}
          {number('observer_eye_mm')}
          {number('observer_offset_mm')}
          {number('walk_mm')}
          {number('target_distance_mm')}
          {number('target_offset_mm')}
          {number('target_bottom_mm')}
          {number('target_top_mm')}
          <NumberInput
            label="Largeur de la cible (mm)"
            range={WIDTH_RANGE}
            empty="comme l’ensemble"
            value={value.target_width_mm}
            onChange={(next) => set({ target_width_mm: Number.isNaN(next) ? null : next })}
          />
        </div>
      </details>
    </fieldset>
  );
}

/** What the screen must hide, from where: named situations measured together, each against its own limit. */
export default function PrivacySightlinePanel({
  path,
  native,
  busy,
  unsaved,
  dirty,
  gapMm,
  project,
  recorded,
  kept,
  panel = 1,
  protectedZones = [],
  perform,
}: Props) {
  const postMm = project && declaredPost(project);
  const [need, show] = useState<Need>(() => kept?.need ?? startingNeed(recorded, gapMm, postMm));
  const setNeed = (next: Need) => {
    if (kept) kept.need = next;
    show(next);
  };
  async function measure() {
    const done = await perform({ operation: 'measure_privacy', path, need });
    if (done && kept?.need === need) kept.need = undefined;
  }
  const root = useRef<HTMLDivElement>(null),
    list = useRef<HTMLDivElement>(null),
    added = useRef(false);
  // The keyboard goes on from the situation just added.
  useEffect(() => {
    if (added.current) list.current?.querySelector<HTMLInputElement>('fieldset:last-of-type input')?.focus();
    added.current = false;
  }, [need.situations.length]);
  const { situations } = need,
    full = situations.length >= MAX_SITUATIONS,
    problem = needProblem(need),
    waiting = !native
      ? 'La mesure demande l’application installée.'
      : unsaved || dirty
        ? 'Enregistrez puis analysez le panneau pour le mesurer.'
        : problem,
    changed = recorded?.current && !sameNeed(need, startingNeed(recorded, gapMm, postMm));
  /** Opens the place where the installation of this situation is set, and puts the keyboard there. */
  function review(name: string, throughJoint: boolean) {
    const post = throughJoint && root.current?.querySelector<HTMLInputElement>('[data-installation] input');
    const details = list.current?.querySelectorAll('details')[situations.findIndex((row) => row.name === name)];
    if (!post && details) details.open = true;
    (post || details?.querySelector('input'))?.focus();
  }
  const replace = (index: number, next: Situation) =>
    setNeed({ ...need, situations: situations.map((row, i) => (i === index ? next : row)) });
  return (
    <div className="privacy-sightlines" ref={root}>
      {recorded && <Measured recorded={recorded} />}
      {recorded?.current && unheld(recorded).length > 0 && (
        <PrivacyVariants
          key={recorded.measured_utc}
          path={path}
          panel={panel}
          protectedZones={protectedZones}
          disabled={busy || !native || unsaved || dirty || !!changed}
          changed={!!changed}
          onReview={review}
          perform={perform}
        />
      )}
      <div ref={list}>
        {situations.map((row, index) => (
          <SituationFields
            key={index}
            value={row}
            removable={situations.length > 1}
            onChange={(next) => replace(index, next)}
            onRemove={() => setNeed({ ...need, situations: situations.filter((_, i) => i !== index) })}
          />
        ))}
      </div>
      <label className="field">
        <span>Ajouter une situation</span>
        <select
          value=""
          disabled={full}
          onChange={(event) => {
            const preset = SIGHTLINE_PRESETS.find(({ id }) => id === event.target.value);
            if (!preset) return;
            added.current = true;
            setNeed({ ...need, situations: [...situations, situationFrom(preset, situations)] });
          }}
        >
          <option value="">{full ? `${MAX_SITUATIONS} situations au plus` : 'Choisir un point de vue…'}</option>
          {SIGHTLINE_PRESETS.map((preset) => (
            <option key={preset.id} value={preset.id}>
              {preset.label}
            </option>
          ))}
        </select>
      </label>
      <div className="form-pair" data-installation={gapMm > 0 || undefined}>
        {(Object.keys(INSTALLATION_FIELDS) as (keyof typeof INSTALLATION_FIELDS)[])
          // A single panel, or panels edge to edge, have no post between them.
          .filter((key) => key !== 'post_width_mm' || gapMm > 0)
          .map((key) => (
            <NumberInput
              key={key}
              label={INSTALLATION_FIELDS[key].label}
              range={INSTALLATION_FIELDS[key]}
              value={need[key]}
              onChange={(value) => setNeed({ ...need, [key]: value })}
            />
          ))}
      </div>
      <button
        type="button"
        className="full"
        disabled={busy || !!waiting}
        aria-describedby="privacy-need-note"
        onClick={() => void measure()}
      >
        <ActionIcon name="check" /> Mesurer et enregistrer
      </button>
      <p id="privacy-need-note" className="helper">
        {waiting ||
          (changed
            ? 'Les situations ont changé depuis la mesure affichée : mesurez à nouveau pour les enregistrer.'
            : 'La liste et ses limites sont enregistrées avec la mesure.')}
      </p>
    </div>
  );
}
