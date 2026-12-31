import { type CSSProperties, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import {
  type Answer,
  blocked,
  byJoint,
  change,
  limitingText,
  outcome,
  share,
  signed,
  type Variant,
} from './densification.ts';
import { VERDICTS } from './privacyNeed';
import { svgImage } from './workbench/display';
import type { ReadonlyZone } from './protectedZones';
import type { Data } from './workbench/types';
import './densification.css';

type Props = {
  path: string;
  panel: number;
  protectedZones: readonly ReadonlyZone[];
  disabled: boolean;
  /** The situations on screen are no longer the measured ones. */
  changed: boolean;
  onReview: (situation: string, throughJoint: boolean) => void;
  perform: (payload: Data) => Promise<Data | undefined>;
};

function Card({
  variant,
  answer,
  disabled,
  onApply,
}: {
  variant: Variant;
  answer: Answer;
  disabled: boolean;
  onApply: () => void;
}) {
  const [width, height] = answer.assembly_mm;
  return (
    <li data-variant={variant.kind} style={{ '--ratio': width / height } as CSSProperties}>
      <div className="variant-drawing">
        <img src={svgImage(variant.assembly_svg)} alt={`${variant.label} : dessin obtenu, vu de face`} />
        <svg viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
          {answer.bands_mm.map(([x, y, w, h], index) => (
            <rect key={index} x={x} y={y} width={w} height={h} />
          ))}
        </svg>
      </div>
      <div>
        <h5>{variant.label}</h5>
        <p>{change(variant)}</p>
        <dl>
          <div>
            <dt>Masse totale</dt>
            <dd>{signed(variant.mass_delta_kg, 2)} kg</dd>
          </div>
          <div>
            <dt>Coupe totale</dt>
            <dd>{signed(variant.cut_length_delta_mm / 1000, 2)} m</dd>
          </div>
          <div>
            <dt>Verdict du panneau</dt>
            <dd>{variant.verdict.label}</dd>
          </div>
          {variant.situations.map((row) => (
            <div key={row.name}>
              <dt>{row.name}</dt>
              <dd>
                {share(row.before_percent)} → {share(row.after_percent)}
                <small>{VERDICTS[row.verdict]}</small>
              </dd>
            </div>
          ))}
        </dl>
        {variant.conflicts.length > 0 && (
          <div className="variant-conflicts" data-blocking={blocked(variant) || undefined}>
            <strong>
              {blocked(variant) ? 'Une fois appliquée, enfreint une règle ou un besoin' : 'À examiner avec l’atelier'}
            </strong>
            <ul>
              {variant.conflicts.map(({ message }) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </div>
        )}
        <button type="button" disabled={disabled} onClick={onApply} aria-label={`Appliquer « ${variant.label} »`}>
          Appliquer et remesurer
        </button>
      </div>
    </li>
  );
}

/** The least metal that hides the target, added only where it is seen; or what keeps any drawing from hiding it. */
export default function PrivacyVariants({ path, panel, protectedZones, disabled, changed, onReview, perform }: Props) {
  // An answer holds for the zones and the panel it was asked with.
  const asked = JSON.stringify([panel, protectedZones]);
  const [found, setFound] = useState<{ asked: string; answer: Answer } | null>(null);
  const zones = protectedZones.length ? { preserved_zones: protectedZones } : {},
    answer = found?.asked === asked ? found.answer : null;
  async function search() {
    const response = await perform({ operation: 'propose_privacy_variants', path, panel, ...zones });
    if (response) setFound({ asked, answer: response as Answer });
  }
  return (
    <section className="privacy-variants" aria-label="Densifier la bande utile">
      <h4>Densifier seulement la bande utile</h4>
      <p>
        La recherche ajoute du métal là où la cible se voit, et nulle part ailleurs. Rien n’est modifié avant votre
        choix.
      </p>
      <button type="button" disabled={disabled} onClick={() => void search()}>
        <ActionIcon name="search" /> {answer ? 'Chercher de nouveau' : 'Chercher où densifier'}
      </button>
      {changed && <p>Mesurez d’abord les situations modifiées ci-dessous.</p>}
      <div role="status">
        {answer?.limiting && (
          <div className="variant-limiting">
            <strong>Aucun dessin ne suffit : l’implantation est en cause.</strong>
            <p>{limitingText(answer.limiting)}</p>
          </div>
        )}
        {answer && !answer.limiting && <p>{outcome(answer)}</p>}
      </div>
      {answer?.limiting && (
        <button
          type="button"
          onClick={() => answer.limiting && onReview(answer.limiting.name, byJoint(answer.limiting))}
        >
          Revoir l’implantation
        </button>
      )}
      {answer && answer.variants.length > 0 && (
        <ul className="variant-cards">
          {answer.variants.map((variant) => (
            <Card
              key={variant.kind}
              variant={variant}
              answer={answer}
              disabled={disabled}
              onApply={() =>
                void perform({
                  operation: 'apply_privacy_variant',
                  path,
                  kind: variant.kind,
                  expected_revision: answer.base_revision,
                  panel,
                  ...zones,
                })
              }
            />
          ))}
        </ul>
      )}
      {answer && answer.refused.length > 0 && (
        <ul className="variant-refused">
          {answer.refused.map((row) => (
            <li key={row.kind}>
              <strong>{row.label}</strong> : {row.reason}
            </li>
          ))}
        </ul>
      )}
      {answer && !answer.limiting && answer.variants.every(blocked) && (
        <button type="button" onClick={() => onReview(answer.wanted[0], false)}>
          Revoir l’implantation
        </button>
      )}
    </section>
  );
}
