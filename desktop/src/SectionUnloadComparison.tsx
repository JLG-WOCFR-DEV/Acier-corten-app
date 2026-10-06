import type { sectionUnloadComparison } from './sectionComparison';
const fmt = (value: number) =>
  new Intl.NumberFormat('fr-FR', {
    maximumSignificantDigits: 5,
    notation: value !== 0 && (Math.abs(value) < 0.0001 || Math.abs(value) >= 1e6) ? 'scientific' : 'standard',
  }).format(value);
export default function SectionUnloadComparison({
  comparison,
}: {
  comparison: ReturnType<typeof sectionUnloadComparison>;
}) {
  const rows = [
    ['appliedMomentNmm', 'Moment appliqué', 'N·mm'],
    ['curvaturePerMm', 'Courbure', 'mm⁻¹'],
    ['rotationRad', 'Rotation', 'rad'],
    ['tipDisplacementMm', 'Déplacement au bout', 'mm'],
  ] as const;
  return (
    <div className="bench-comparison-results">
      <p role="status">
        Étape mémorisée : {fmt(comparison.reference.unloadFraction * 100)} % du moment initial retiré. Étape consultée :{' '}
        {fmt(comparison.selected.unloadFraction * 100)} %.
      </p>
      <p>
        Écarts signés : étape consultée − étape mémorisée. Les déplacements utilisent le même repère de comparaison que
        la forme du coupon. Parcourir les étapes dans les deux sens ne calcule aucun rechargement.
      </p>
      <dl className="bench-results">
        {rows.map(([key, label, unit]) => (
          <div key={key}>
            <dt>Écart de {label.toLocaleLowerCase('fr-FR')}</dt>
            <dd>
              {fmt(comparison.difference[key])} {unit}
            </dd>
            <p>
              Mémorisée : {fmt(comparison.reference[key])} {unit}
              <br />
              Consultée : {fmt(comparison.selected[key])} {unit}
            </p>
          </div>
        ))}
      </dl>
      <p>
        {comparison.selected.completeUnloading
          ? 'L’étape consultée est libre après décharge complète.'
          : 'Un moment extérieur reste appliqué à l’étape consultée ; elle n’est pas un état résiduel libre.'}
      </p>
    </div>
  );
}
