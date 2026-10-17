export type ModelAssessment = {
  status: string;
  messages: string[];
  limitations: string[];
  yield: {
    status: string;
    strength_MPa: number | null;
    stress_MPa: number;
    ratio: number | null;
    source: string | null;
    thickness_range_mm: number[] | null;
  };
  geometric: {
    status: string;
    max_normal_mm: number;
    deflection_over_thickness: number;
    indicative_threshold: number;
    normative: false;
  };
  fatigue: { status: string; application: string; cycles: number | null; life_cycles: null };
  permanent_set: { status: string; residual_displacement_mm: null };
};
export const assessmentTitle: Record<string, string> = {
  beyond_elastic_model: 'Limite élastique atteinte',
  review_required: 'Hypothèses à examiner',
  missing_data: 'Résistance matière non évaluée',
  no_limit_detected: 'Sous la limite renseignée · non qualifié',
};
const fmt = (n: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(n);
export default function AssessmentCard({ value, compact = false }: { value?: ModelAssessment; compact?: boolean }) {
  if (!value) return null;
  const y = value.yield,
    g = value.geometric;
  if (compact)
    return (
      <details className={'model-assessment compact ' + (y.status === 'limit_reached' ? 'exceeded' : '')}>
        <summary>{assessmentTitle[value.status] ?? value.status} · pli permanent non calculé</summary>
        <AssessmentCard value={value} />
      </details>
    );
  return (
    <section
      className={'model-assessment ' + (y.status === 'limit_reached' ? 'exceeded' : '')}
      aria-label="Limites du modèle mécanique"
    >
      <strong>{assessmentTitle[value.status] ?? value.status}</strong>
      <div className="model-assessment-values">
        <span>
          Contrainte / limite : <b>{y.ratio == null ? 'non évalué' : fmt(y.ratio * 100) + ' %'}</b>
        </span>
        <span>
          Flèche / épaisseur : <b>{fmt(g.deflection_over_thickness)}</b>
        </span>
      </div>
      {value.messages.length > 0 && (
        <ul>
          {value.messages.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
      <p>
        <b>Pli permanent : non calculé.</b> La vue montre la réponse élastique sous charge ; elle ne montre pas la forme
        après déchargement.
      </p>
      <details>
        <summary>Matière, répétitions et limites de lecture</summary>
        <p>
          {y.strength_MPa == null
            ? 'Aucune limite élastique renseignée.'
            : `Limite saisie : ${fmt(y.strength_MPa)} MPa, pour ${y.thickness_range_mm?.map(fmt).join(' à ')} mm. Source : ${y.source}.`}
        </p>
        <p>
          {value.fatigue.application === 'repeated'
            ? `Charge répétée · ${value.fatigue.cycles == null ? 'nombre de cycles inconnu' : fmt(value.fatigue.cycles) + ' cycles renseignés'}. Fatigue à évaluer ; durée de vie non calculée.`
            : 'Fatigue non évaluée. Une flexion répétée ne provoque pas nécessairement un pli permanent ; elle peut amorcer des fissures.'}
        </p>
        <p>
          Une flèche / épaisseur supérieure à {fmt(g.indicative_threshold)} déclenche une alerte indicative, sans valeur
          normative. Le flambement n’est pas analysé.
        </p>
        {value.limitations.map((m) => (
          <p key={m}>{m}</p>
        ))}
      </details>
    </section>
  );
}
