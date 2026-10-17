import type { ViewData } from '../plateGeometry';

export const fmt = (v: number | undefined) =>
  v === undefined ? '—' : new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(v);

/** Mass, weight and real thickness of the displayed sheet. */
export function View3DStats({ data }: { data: ViewData }) {
  return (
    <div className="view3d-stats">
      <div>
        <span>Masse de la tôle</span>
        <strong>
          {fmt(data.mass_kg)} <small>kg</small>
        </strong>
      </div>
      <div>
        <span>Poids à 9,80665 m/s²</span>
        <strong>
          {fmt(data.weight_N)} <small>N</small>
        </strong>
      </div>
      <div>
        <span>Épaisseur réelle</span>
        <strong>
          {fmt(data.thickness_mm)} <small>mm</small>
        </strong>
      </div>
    </div>
  );
}
