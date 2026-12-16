import { useMemo } from 'react';
import type { ViewData } from './plateGeometry';
import { resultOutline } from './resultDrawingModel';
export default function ResultDrawing({ data }: { data: ViewData }) {
  const outline = useMemo(() => resultOutline(data), [data]);
  if (!outline)
    return (
      <p role="status">
        Le contour du maillage sélectionné ne peut pas être affiché. Les valeurs et le rapport restent consultables.
      </p>
    );
  return (
    <section className="result-plan" aria-label="Géométrie du calcul sélectionné">
      <div className="result-plan-dimensions">
        {data.width_mm} × {data.height_mm} mm · épaisseur {data.thickness_mm} mm
      </div>
      <svg
        viewBox={`0 0 ${data.width_mm} ${data.height_mm}`}
        role="img"
        aria-label={`Contour non déformé du calcul ${data.run_id ?? 'sélectionné'}, panneau ${data.panel}`}
      >
        <path className="result-outline" d={outline} fillRule="evenodd" />
      </svg>
      <p>Contour du maillage enregistré · non déformé · sans carte de contraintes. X → · Y ↑ · Z ⊙</p>
    </section>
  );
}
