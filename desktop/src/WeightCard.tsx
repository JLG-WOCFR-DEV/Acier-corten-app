import './weightCards.css';
import { weightAccount, type WeightInput } from './weightAccount';
import { decimals, number } from './workbench/display';

type WeightCardProps = {
  input: WeightInput;
  material: string | undefined;
  /** The density goes with the grade proposed at creation, which Oxymax has not confirmed. */
  proposed: boolean;
  /** Where the metal area was measured. */
  source: string;
};

const vector = (values: readonly number[]) => values.map((value) => number(value)).join(' ; ') + ' N';

/** What the panel weighs and what the calculation applies: two questions kept side by side, never added. */
export default function WeightCard({ input, material, proposed, source }: WeightCardProps) {
  const account = weightAccount(input);
  if (!account)
    return (
      <p className="helper" data-weight-card="missing">
        Masse non disponible : il manque la surface analysée, l’épaisseur ou la masse volumique.
      </p>
    );
  const known = account.accessories.filter((item) => item.massKg !== null);
  const atLeast = known.reduce((sum, item) => sum + item.massKg!, account.massKg);
  const share = Math.round(account.gravityShare * 100);
  return (
    <section className="weight-card" data-weight-card aria-label="Masse et charges du panneau">
      <h3>Masse et charges</h3>
      <dl>
        <dt>Surface nette de tôle</dt>
        <dd>
          {decimals(account.areaMm2 / 1e6, 4)} m² <small>{source}</small>
        </dd>
        <dt>Épaisseur</dt>
        <dd>{decimals(input.thicknessMm, 2)} mm</dd>
        <dt>Masse volumique</dt>
        <dd>
          {decimals(input.densityKgM3, 0)} kg/m³{' '}
          <small>
            {material?.trim() || 'matière sans nom'}
            {proposed && !material?.includes('à confirmer') ? ', proposée par défaut, à confirmer' : ''}
          </small>
        </dd>
        <dt>Masse de la tôle</dt>
        <dd>
          <strong>{decimals(account.massKg, 3)} kg</strong>
        </dd>
        {account.accessories.map((item) => (
          <div key={item.label}>
            <dt>{item.label}</dt>
            <dd>
              {item.massKg === null ? 'masse inconnue' : `${decimals(item.massKg, 2)} kg`} <small>{item.note}</small>
            </dd>
          </div>
        ))}
        <dt>Masse totale posée</dt>
        <dd>
          Inconnue <small>au moins {decimals(atLeast, 2)} kg</small>
        </dd>
      </dl>
      <h4>Ce que le calcul applique</h4>
      <dl>
        <dt>Poids propre [X ; Y ; Z]</dt>
        <dd>
          {share === 0 ? (
            'Aucun : ce cas laisse le poids de côté'
          ) : (
            <>
              {vector(account.gravityN)}
              {Math.abs(share - 100) > 1 && <small>{share} % de la pesanteur normale</small>}
            </>
          )}
        </dd>
        <dt>Pression sur le métal (Z)</dt>
        <dd>{account.pressureN === 0 ? 'Aucune' : `${number(account.pressureN)} N`}</dd>
        <dt>Total [X ; Y ; Z]</dt>
        <dd>{vector(account.totalN)}</dd>
      </dl>
      <p className="helper">
        Poids de référence : {number(account.referenceN)} N à 9,80665 m/s². C’est un repère, il n’est pas ajouté au
        calcul.
      </p>
      {account.doubled && (
        <p className="weight-warning" role="note">
          La pression saisie vaut déjà le poids de la tôle, et la gravité l’applique aussi : le poids compte deux fois.
          Mettez la pression ou la gravité Z à zéro.
        </p>
      )}
    </section>
  );
}
