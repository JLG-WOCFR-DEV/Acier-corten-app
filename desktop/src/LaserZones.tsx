import { useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { decimals } from './workbench/display';
import type { Data } from './workbench/types';
import type { LaserInspectionData, LaserSpot, MetalWidthMapData } from './services/contracts/laserZones';
import './laserZones.css';

const LEVELS = { crossed: 'Repère dépassé', near: 'Proche du repère', clear: 'Au large du repère' } as const;
const TONES = { crossed: 'badge warning', near: 'badge neutral', clear: 'badge neutral' } as const;
const BETWEEN = { cuts: 'entre deux découpes', edge: 'entre une découpe et le bord', neck: 'au col d’un contour' };
const CLEARANCES = {
  enough: 'dégagement suffisant',
  short: 'dégagement insuffisant',
  unknown: 'dégagement inconnu',
} as const;
const mm = (value: number) => `${decimals(value, 1)} mm`;

/** What the drawing measures by zone, against each threshold and its origin. Reads the analysis, changes nothing. */
export default function LaserZones({
  path,
  revision,
  panel,
  disabled,
  perform,
  onLocate,
}: {
  path: string;
  revision: string;
  panel: number;
  disabled: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onLocate: (panel: number, finding: Data) => void;
}) {
  const [result, setResult] = useState<LaserInspectionData | null>(null),
    [widthMap, setWidthMap] = useState<MetalWidthMapData | null>(null),
    [issue, setIssue] = useState('');
  const report = result?.panel === panel && result.revision === revision ? result : null;
  const shownMap = widthMap?.panel === panel && widthMap.revision === revision ? widthMap : null;
  async function inspect() {
    setIssue('');
    const answer = await perform({ operation: 'inspect_laser_zones', path, panel, expected_revision: revision });
    if (answer) setResult(answer as LaserInspectionData);
    else setIssue('Inspection interrompue. Réessayez.');
  }
  async function inspectWidths() {
    setIssue('');
    const answer = await perform({ operation: 'inspect_metal_width_map', path, panel, expected_revision: revision });
    if (answer) setWidthMap(answer as MetalWidthMapData);
    else setIssue('Carte des largeurs interrompue. Réessayez.');
  }
  const locate = (position: readonly number[], message: string, short = 'Localiser') => (
    <button
      type="button"
      className="link"
      disabled={disabled}
      aria-label={`${short} : ${message}`}
      onClick={() => onLocate(panel, { code: 'LASER_ZONE', severity: 'warning', message, position_mm: position })}
    >
      {short} ↗
    </button>
  );
  const spotLine = ([spot, ...others]: LaserSpot[]) => {
    const message = `métal de ${mm(spot.width_mm)} ${BETWEEN[spot.between]}`;
    return (
      <>
        <strong>{mm(spot.width_mm)}</strong> {BETWEEN[spot.between]}
        {spot.free_length_mm > 0 && `, sur ${mm(spot.free_length_mm)} de long`}. Repère {mm(spot.threshold_mm)} (
        {spot.rule.label}). <span className={TONES[spot.level]}>{LEVELS[spot.level]}</span>{' '}
        {others.length
          ? [spot, ...others].map((same, i) => (
              <span key={i}>{locate(same.position_mm, message, `Endroit ${i + 1}`)} </span>
            ))
          : locate(spot.position_mm, message)}
      </>
    );
  };
  // A regular drawing repeats the same passage: one line, with each place it occurs.
  const passages = new Map<string, LaserSpot[]>();
  for (const spot of report?.spots ?? []) {
    const alike = [mm(spot.width_mm), spot.between, mm(spot.free_length_mm), spot.threshold_mm].join('|');
    passages.set(alike, [...(passages.get(alike) ?? []), spot]);
  }
  return (
    <section className="laser-zones" aria-labelledby="laser-zones-title">
      <h3 id="laser-zones-title">Inspection laser</h3>
      <button type="button" className="full" disabled={disabled} onClick={() => void inspect()}>
        <ActionIcon name="measure" /> {report ? 'Refaire l’inspection' : 'Mesurer le métal par zone'}
      </button>
      <button type="button" className="full" disabled={disabled} onClick={() => void inspectWidths()}>
        <ActionIcon name="measure" />{' '}
        {shownMap ? 'Actualiser la carte des largeurs' : 'Carte continue des largeurs de métal'}
      </button>
      {issue && <p role="alert">{issue}</p>}
      {shownMap && (
        <div className="width-map-card">
          <h4>Carte des largeurs de métal</h4>
          <p>
            Plus étroit : <strong>{shownMap.min_label}</strong> · pas affiché {mm(shownMap.step_mm)} · repère{' '}
            {mm(shownMap.threshold_mm)}
            {shownMap.rule ? ` (${shownMap.rule.label})` : ''}.{' '}
            {shownMap.narrowest_position_mm &&
              locate(shownMap.narrowest_position_mm, `largeur locale la plus fine (${shownMap.min_label})`)}
          </p>
          <div className="width-map-frame">
            <img
              src={shownMap.image_png}
              alt={`Carte continue des largeurs de métal du panneau ${panel}, pas de ${mm(shownMap.step_mm)}, plus étroit ${shownMap.min_label}.`}
            />
          </div>
          <ul className="width-map-legend">
            {shownMap.bands.map((band) => (
              <li key={band.key}>
                <span className="width-map-swatch" data-band={band.key} aria-hidden="true" />
                {band.label} — {decimals(band.area_percent, 1)} %
              </li>
            ))}
          </ul>
          <p className="helper">{shownMap.notice}</p>
        </div>
      )}
      {report && (
        <div>
          <h4>Métal le plus étroit</h4>
          <p>{report.narrowest ? spotLine([report.narrowest]) : 'Aucun passage étroit entre deux bords.'}</p>
          {report.spots.length > 1 && (
            <details>
              <summary>Les {report.spots.length} passages les plus étroits</summary>
              <ol>
                {[...passages].map(([alike, spots]) => (
                  <li key={alike}>{spotLine(spots)}</li>
                ))}
              </ol>
            </details>
          )}
          <h4>Longueur de coupe locale</h4>
          <p>
            <strong>{decimals(report.density.value_m_per_m2, 1)} m/m²</strong> au plus, sur{' '}
            {decimals(report.density.window_mm, 0)} mm de côté. Repère {decimals(report.density.limit_m_per_m2, 1)} m/m²
            ({report.density.rule.label}).{' '}
            <span className={TONES[report.density.level]}>{LEVELS[report.density.level]}</span>{' '}
            {locate(
              report.density.position_mm,
              `coupe la plus dense, ${decimals(report.density.value_m_per_m2, 1)} m/m²`,
            )}
          </p>
          <p className="helper">{report.density.note}</p>
          <h4>Amorçages</h4>
          <p>
            {report.piercing.closed_contours} contours fermés, dont {report.piercing.openings} ajours.{' '}
            {report.piercing.required_mm === null
              ? 'Aucune règle d’amorçage : dégagement inconnu pour tous les ajours.'
              : `Dégagement demandé : ${mm(report.piercing.required_mm)} (${report.piercing.rule?.label}). ${report.piercing.counts.short} ajour(s) trop petits.`}
          </p>
          {report.piercing.smallest.length > 0 && (
            <details>
              <summary>
                {report.piercing.smallest.length === 1
                  ? 'Le plus petit ajour'
                  : `Les ${report.piercing.smallest.length} plus petits ajours`}
              </summary>
              <ol>
                {report.piercing.smallest.map((opening) => (
                  <li key={opening.contour}>
                    {mm(opening.clearance_mm)} jusqu’au contour, {CLEARANCES[opening.status]}.{' '}
                    {locate(opening.position_mm, `ajour avec ${mm(opening.clearance_mm)} de dégagement`)}
                  </li>
                ))}
              </ol>
            </details>
          )}
          <details>
            <summary>
              {report.zones.filter((z) => z.level === 'crossed').length} zones sur {report.zones.length} dépassent un
              repère
            </summary>
            <table>
              <thead>
                <tr>
                  <th scope="col">Zone</th>
                  <th scope="col">Coupe m/m²</th>
                  <th scope="col">Métal mm</th>
                  <th scope="col">Ajours</th>
                  <th scope="col">Lecture</th>
                </tr>
              </thead>
              <tbody>
                {report.zones.map((zone) => (
                  <tr key={zone.id} data-level={zone.level}>
                    <th scope="row">{zone.id}</th>
                    <td>{decimals(zone.density_m_per_m2, 1)}</td>
                    <td>{zone.narrowest_mm === null ? '—' : decimals(zone.narrowest_mm, 1)}</td>
                    <td>{zone.openings}</td>
                    <td>
                      {LEVELS[zone.level]}{' '}
                      {locate(
                        [(zone.bounds_mm[0] + zone.bounds_mm[2]) / 2, (zone.bounds_mm[1] + zone.bounds_mm[3]) / 2],
                        `zone ${zone.id}`,
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="helper">
              Colonnes A, B, C de gauche à droite, lignes de haut en bas. « — » : pas de passage parmi les plus étroits.
            </p>
          </details>
        </div>
      )}
    </section>
  );
}
