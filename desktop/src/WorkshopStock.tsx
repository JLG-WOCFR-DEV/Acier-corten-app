import type { StockEntry } from './workshopForm';

const labels = {
  reference: 'Référence',
  grade: 'Nuance',
  thickness_mm: 'Épaisseur (mm)',
  tolerance_mm: 'Tolérance ± (mm)',
  width_mm: 'Largeur utile (mm)',
  height_mm: 'Longueur utile (mm)',
  source: 'Source ou devis',
  date: 'Date de la source',
};
const availability = { capacity: 'Capacité machine', quote: 'Sur devis', confirmed: 'Disponible pour cette commande' };
const processes = { laser_fibre: 'Laser fibre', plasma: 'Plasma', jet_eau: 'Jet d’eau' };

export default function WorkshopStock({
  rows,
  onChange,
}: {
  rows: StockEntry[];
  onChange: (rows: StockEntry[]) => void;
}) {
  function edit(index: number, patch: Partial<StockEntry>) {
    onChange(rows.map((row, i) => (i === index ? { ...row, availability: 'quote', ...patch } : row)));
  }
  return (
    <fieldset>
      <legend>Références de tôle de cet atelier</legend>
      <p>
        Pour confirmer une disponibilité, enregistrez la référence, analysez le dessin, puis confirmez la commande pour
        cette géométrie.
      </p>
      {rows.map((row, i) => (
        <fieldset key={i}>
          <legend>Tôle {i + 1}</legend>
          {(Object.keys(labels) as (keyof typeof labels)[]).map((key) => {
            const numeric = key.endsWith('_mm');
            return (
              <label key={key}>
                {labels[key]}
                <input
                  required={key !== 'tolerance_mm'}
                  type={numeric ? 'number' : key === 'date' ? 'date' : 'text'}
                  step={numeric ? 'any' : undefined}
                  value={numeric ? (Number.isFinite(row[key] as number) ? (row[key] as number) : '') : (row[key] ?? '')}
                  onChange={(e) =>
                    edit(i, { [key]: numeric ? (e.target.value ? e.target.valueAsNumber : null) : e.target.value })
                  }
                />
              </label>
            );
          })}
          <label>
            Procédé
            <select value={row.process} onChange={(e) => edit(i, { process: e.target.value as StockEntry['process'] })}>
              {Object.entries(processes).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Disponibilité
            <select
              value={row.availability}
              onChange={(e) => edit(i, { availability: e.target.value as StockEntry['availability'] })}
            >
              {Object.entries(availability).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={() => onChange(rows.filter((_, j) => j !== i))}>
            Retirer cette référence
          </button>
        </fieldset>
      ))}
      <button
        type="button"
        disabled={rows.length >= 48}
        onClick={() =>
          onChange([
            ...rows,
            {
              reference: '',
              grade: '',
              source: '',
              date: '',
              thickness_mm: null,
              tolerance_mm: null,
              width_mm: null,
              height_mm: null,
              process: 'laser_fibre',
              availability: 'quote',
            },
          ])
        }
      >
        Ajouter une référence de tôle
      </button>
    </fieldset>
  );
}
