import { useMemo, useState } from 'react';
import { sectionShapeView } from './sectionShape';
const fmt = (value: number) =>
  new Intl.NumberFormat('fr-FR', {
    maximumSignificantDigits: 5,
    notation: value !== 0 && (Math.abs(value) < 0.0001 || Math.abs(value) >= 1e6) ? 'scientific' : 'standard',
  }).format(value);
const tickFmt = (value: number) =>
  new Intl.NumberFormat('fr-FR', {
    maximumSignificantDigits: 3,
    notation: value !== 0 && (Math.abs(value) < 0.01 || Math.abs(value) >= 1000) ? 'scientific' : 'standard',
  }).format(value);
export default function SectionCouponPreview({
  lengthMm,
  loadedCurvaturePerMm,
  currentCurvaturePerMm,
  completeUnloading,
}: {
  lengthMm: number;
  loadedCurvaturePerMm: number;
  currentCurvaturePerMm: number;
  completeUnloading: boolean;
}) {
  const [gain, setGain] = useState(1);
  const calculation = useMemo(() => {
    try {
      return { view: sectionShapeView(lengthMm, loadedCurvaturePerMm, currentCurvaturePerMm, gain), error: '' };
    } catch (e) {
      return { view: null, error: e instanceof Error ? e.message : 'Ligne médiane indisponible.' };
    }
  }, [lengthMm, loadedCurvaturePerMm, currentCurvaturePerMm, gain]);
  const view = calculation.view;
  return (
    <section className="coupon-preview" aria-labelledby="coupon-preview-title">
      <h4 id="coupon-preview-title">Forme du coupon pendant la décharge</h4>
      <p>
        Ligne médiane en petites déformations, avec origine et tangente alignées pour comparer les formes. Une courbure
        positive du banc met la face +z en traction et déplace la ligne vers −z. Ce repère ne simule pas d’appui ;
        largeur, épaisseur et outillage ne sont pas dessinés.
      </p>
      <label>
        Amplification verticale de la forme
        <select
          aria-label="Amplification verticale de la forme"
          value={gain}
          onChange={(e) => setGain(Number(e.target.value))}
        >
          <option value="1">×1 · mêmes échelles horizontale et verticale</option>
          <option value="5">×5 · déplacements verticaux amplifiés</option>
          <option value="20">×20 · déplacements verticaux amplifiés</option>
        </select>
      </label>
      <p className="coupon-scale-note">
        Amplification verticale ×{gain}.{' '}
        {gain === 1
          ? 'Les deux axes ont la même échelle.'
          : 'La forme est exagérée verticalement ; les valeurs numériques restent celles du modèle.'}{' '}
        Le cadre reste fixe pendant le parcours de décharge.
      </p>
      {calculation.error && (
        <p role="alert" className="bend-errors">
          {calculation.error}
        </p>
      )}
      {view && (
        <>
          <dl className="bench-results coupon-displacements">
            <div>
              <dt>Déplacement au bout sous charge</dt>
              <dd>{fmt(view.loaded.tipDisplacementMm)} mm</dd>
            </div>
            <div>
              <dt>Déplacement au bout à cette étape</dt>
              <dd>{fmt(view.current.tipDisplacementMm)} mm</dd>
            </div>
          </dl>
          <p className="coupon-state">
            {completeUnloading
              ? 'Forme après décharge complète.'
              : 'Forme avec un moment encore appliqué ; ce n’est pas un pli résiduel libre.'}
          </p>
          <svg
            className="curve-chart coupon-chart"
            viewBox="0 0 560 310"
            role="img"
            aria-label={`Ligne médiane du coupon, amplification verticale ×${gain}. Trait plein sous charge, pointillés à l’étape sélectionnée, référence plate en traits fins.`}
          >
            <text x="80" y="24">
              Déplacement vertical (mm)
            </text>
            {[-1, 0, 1].map((f) => (
              <g key={f}>
                <line className="curve-grid" x1="80" x2="500" y1={view.originY - f * 90} y2={view.originY - f * 90} />
                <text x={view.originX - 12} y={view.originY - f * 90 + 4} textAnchor="end">
                  {tickFmt(f * view.verticalTickMm)}
                </text>
              </g>
            ))}
            <line className="curve-axis" x1={view.originX} x2={view.originX} y1="50" y2="230" />
            <line className="coupon-flat" x1={view.originX} x2={view.endX} y1={view.originY} y2={view.originY} />
            <polyline
              className="curve-line coupon-loaded"
              points={view.loadedPixels.map((p) => `${p.x},${p.y}`).join(' ')}
            />
            <polyline
              className="bench-current coupon-current"
              points={view.currentPixels.map((p) => `${p.x},${p.y}`).join(' ')}
            />
            <circle
              className="curve-selected coupon-tip"
              cx={view.currentPixels.at(-1)!.x}
              cy={view.currentPixels.at(-1)!.y}
              r="4"
            />
            <text x={view.originX} y="260" textAnchor="middle">
              0
            </text>
            <text x={view.endX} y="260" textAnchor="middle">
              {fmt(lengthMm)}
            </text>
            <text x="280" y="295" textAnchor="middle">
              Position sur la longueur (mm)
            </text>
          </svg>
          <p>
            Trait plein : sous charge. Pointillés et point : étape sélectionnée. Traits fins : référence plate. Le
            déplacement au bout est relatif au repère de comparaison, pas une cote de fabrication.
          </p>
        </>
      )}
    </section>
  );
}
