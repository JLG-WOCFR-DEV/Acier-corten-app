import type { dxfChecks } from './services/contracts/geometry';

const LABELS: Record<(typeof dxfChecks)[number], string> = {
  unit: 'Unité',
  entities: 'Entités de découpe',
  closed: 'Contours fermés',
  duplicates: 'Traits en double',
  crossings: 'Croisements et tangences',
  topology: 'Pièces et ouvertures',
  box: 'Encombrement',
  deviation: 'Écart au dessin',
  layers: 'Calques',
  direction: 'Sens de parcours',
};
type Check = { id: keyof typeof LABELS; passed: boolean | null; detail: string };

/** What was read back from the written DXF, property by property. The analysis refuses a file that fails one. */
export default function DxfChecks({ checks }: { checks?: readonly Check[] }) {
  if (!checks?.length)
    return <p className="helper">Contours comparés au dessin. Réanalysez pour lire le détail du DXF relu.</p>;
  return (
    <>
      <h4>DXF relu après écriture</h4>
      <ul className="dxf-checks">
        {checks.map((check) => (
          <li key={check.id}>
            {LABELS[check.id]} : {check.detail}
            {check.passed === false && ' (à corriger)'}
          </li>
        ))}
      </ul>
      <p className="helper">
        Contours nominaux : aucune compensation du trait de coupe. L’atelier l’applique dans sa programmation.
      </p>
    </>
  );
}
