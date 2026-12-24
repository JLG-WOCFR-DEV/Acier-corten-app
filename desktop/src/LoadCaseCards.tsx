import './weightCards.css';
import type { Ref } from 'react';
import { CALCULABLE_CASES, caseLoads, completedCases, enteredCase, siteCase, type Edge, type Loads } from './loadCases';
import { siteOf, type Site } from './siteForm';
import { decimals, number } from './workbench/display';

type Mechanics = Parameters<typeof enteredCase>[0];
type LoadCaseCardsProps = {
  mechanics: Mechanics;
  /** « Site et pose » as declared; its provisional values stand in when it is not. */
  site: Site | null | undefined;
  /** Indicators of the last analysis, which hold the beam estimate for the site. */
  metrics: unknown;
  /** Runs of this panel, newest first. */
  runs: Parameters<typeof completedCases>[0];
  onChoose: (support: string, loads: Loads) => void;
  onShowRun: (id: string) => void;
  onSite?: () => void;
  first?: Ref<HTMLButtonElement>;
};

const LINES: Record<Edge, [number, number, number, number]> = {
  top: [14, 10, 58, 10],
  bottom: [14, 62, 58, 62],
  left: [14, 10, 14, 62],
  right: [58, 10, 58, 62],
};

/** The panel seen from the front, held edges thick, loads as arrows. `into` is a load across the sheet. */
function Schema({ edges, clamped, load }: { edges: readonly Edge[]; clamped: boolean; load: 'down' | 'into' | null }) {
  return (
    <svg className="case-schema" viewBox="0 0 72 76" width="72" height="76" aria-hidden="true" focusable="false">
      <rect x="14" y="10" width="44" height="52" className="case-sheet" />
      {edges.map((edge) => {
        const [x1, y1, x2, y2] = LINES[edge];
        return <line key={edge} {...{ x1, y1, x2, y2 }} className={clamped ? 'case-clamped' : 'case-held'} />;
      })}
      {load === 'down' && <path className="case-load" d="M36 22 V46 M30 40 L36 47 L42 40" />}
      {load === 'into' && (
        <g className="case-load">
          <circle cx="36" cy="36" r="8" />
          <path d="M30.5 30.5 L41.5 41.5 M41.5 30.5 L30.5 41.5" />
        </g>
      )}
    </svg>
  );
}

const SUPPORT_TEXT: Record<string, { text: string; edges: Edge[]; clamped: boolean }> = {
  clamped_perimeter: { text: 'Pourtour encastré.', edges: ['top', 'bottom', 'left', 'right'], clamped: true },
  clamped_bottom: { text: 'Bord inférieur encastré.', edges: ['bottom'], clamped: true },
  simply_supported_perimeter: {
    text: 'Pourtour simplement appuyé.',
    edges: ['top', 'bottom', 'left', 'right'],
    clamped: false,
  },
};

function otherLoads({ loads }: Mechanics) {
  const pressure = loads.pressure_MPa;
  const gravity = loads.gravity_m_s2;
  return [
    pressure === 0
      ? 'Aucune pression.'
      : `Pression ${number(Math.abs(pressure) * 1000)} kN/m² vers ${pressure > 0 ? '+Z' : '−Z'}, sur le métal restant.`,
    gravity.every((value) => value === 0)
      ? 'Poids non appliqué.'
      : `Gravité [${gravity.map((value) => number(value)).join(' ; ')}] m/s².`,
  ].join(' ');
}

export default function LoadCaseCards({
  mechanics,
  site: declared,
  metrics,
  runs: panelRuns,
  onChoose,
  onShowRun,
  onSite,
  first,
}: LoadCaseCardsProps) {
  const entered = enteredCase(mechanics);
  const other = entered ? null : SUPPORT_TEXT[mechanics.support];
  const site = siteCase(siteOf({ site: declared }), !!declared, metrics);
  const { estimate } = site;
  const runs = completedCases(panelRuns);
  return (
    <div className="case-cards">
      {CALCULABLE_CASES.map((item, index) => {
        const chosen = entered?.id === item.id;
        const run = runs[item.id];
        return (
          <article key={item.id} className="case-card" data-case={item.id} data-chosen={chosen || undefined}>
            <Schema edges={item.edges} clamped={item.clamped} load={item.id === 'handling' ? 'into' : 'down'} />
            <div>
              <h3>{item.title}</h3>
              <p>{item.held}</p>
              <p>{item.weight} Aucune pression.</p>
              <div className="case-actions">
                <button
                  type="button"
                  ref={index === 0 ? first : undefined}
                  aria-pressed={chosen}
                  onClick={() => onChoose(item.support, caseLoads(item))}
                >
                  {chosen ? 'Cas choisi' : 'Choisir ce cas'}
                </button>
                {run && (
                  <button type="button" onClick={() => onShowRun(run)}>
                    Revoir son calcul
                  </button>
                )}
              </div>
            </div>
          </article>
        );
      })}
      <article className="case-card" data-case="site">
        <Schema edges={site.edges} clamped={site.clamped} load="into" />
        <div>
          <h3>
            Pose de site <span className="case-tag">estimation seulement</span>
          </h3>
          <p>{site.held}. Vent perpendiculaire à la tôle, dans un sens ou dans l’autre.</p>
          <p>
            Vent {decimals(site.windKnM2, 2)} kN/m²,{' '}
            {site.windDeclared ? 'déclaré avec sa source' : 'valeur provisoire'}
            {estimate ? `, soit ${decimals(estimate.designKnM2, 2)} kN/m² de calcul` : ''}.
          </p>
          {estimate ? (
            <p>
              Poutre équivalente : flèche {decimals(estimate.deflectionMm, 1)} mm
              {estimate.limitMm !== null ? ` pour ${decimals(estimate.limitMm, 1)} mm visés` : ''}
              {estimate.yieldRatio !== null
                ? `, ${decimals(estimate.yieldRatio * 100, 0)} % de la limite élastique`
                : ''}
              .
            </p>
          ) : (
            <p>Estimation à refaire : analysez le dessin avec ce site.</p>
          )}
          <p className="helper">
            Ces appuis réels ne sont pas repris par éléments finis. Le pourtour encastré ne les remplace pas.
          </p>
          {onSite && (
            <div className="case-actions">
              <button type="button" onClick={onSite}>
                Site et pose…
              </button>
            </div>
          )}
        </div>
      </article>
      {other && (
        <article className="case-card" data-case="other" data-chosen>
          <Schema
            edges={other.edges}
            clamped={other.clamped}
            load={
              mechanics.loads.pressure_MPa !== 0 || mechanics.loads.gravity_m_s2[2] !== 0
                ? 'into'
                : mechanics.loads.gravity_m_s2[1] !== 0
                  ? 'down'
                  : null
            }
          />
          <div>
            <h3>Cas saisi actuellement</h3>
            <p>{other.text}</p>
            <p>{otherLoads(mechanics)}</p>
            <p className="helper">Il ne correspond à aucune des situations ci-dessus.</p>
          </div>
        </article>
      )}
    </div>
  );
}
