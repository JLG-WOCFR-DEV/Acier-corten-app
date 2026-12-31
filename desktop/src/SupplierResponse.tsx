import { useState } from 'react';
import { ActionIcon } from './ActionIcon';
import type { Data } from './workbench/types';

/** Rules a reply can confirm here, each with one measured value; the others stay in the workshop profile. */
export const REPLY_RULES = [
  { key: 'bridges', label: 'Largeur minimale des ponts', unit: 'mm' },
  { key: 'holes', label: 'Dimension minimale des évidements', unit: 'mm' },
  { key: 'borders', label: 'Distance minimale aux bords', unit: 'mm' },
  { key: 'tolerance', label: 'Tolérance de découpe', unit: 'mm' },
  { key: 'inner_radius', label: 'Rayon intérieur minimal', unit: 'mm' },
  { key: 'lead_in', label: 'Distance d’amorçage au contour', unit: 'mm' },
  { key: 'slots', label: 'Largeur minimale des fentes', unit: 'mm' },
  { key: 'kerf', label: 'Largeur du trait de coupe', unit: 'mm' },
  { key: 'warp', label: 'Voile admis après découpe', unit: 'mm/m' },
  { key: 'open_area', label: 'Ajour global maximal', unit: '%' },
  { key: 'cut_density', label: 'Densité de coupe maximale', unit: 'm/m2' },
  { key: 'handling', label: 'Masse maniable par personne', unit: 'kg' },
] as const;
const UNIT_LABELS: Record<string, string> = { mm: 'mm', '%': '%', 'm/m2': 'm/m²', kg: 'kg', 'mm/m': 'mm/m' };
const DECISIONS: Record<string, string> = {
  accepted: 'Acceptée',
  accepted_with_reservations: 'Acceptée avec réserves',
  refused: 'Refusée',
};

/** The confirmed_rules payload for the values typed; an empty field confirms nothing. */
export function confirmedRules(values: Record<string, string>): Record<string, Data> {
  const rules: Record<string, Data> = {};
  for (const rule of REPLY_RULES) {
    const typed = (values[rule.key] ?? '').trim().replace(',', '.');
    if (!typed) continue;
    const value = Number(typed);
    rules[rule.key] = {
      value: `${rule.label} : ${typed} ${UNIT_LABELS[rule.unit]}`,
      measurement: { unit: rule.unit, value },
    };
  }
  return rules;
}

const today = () => new Date().toISOString().slice(0, 10);

export default function SupplierResponse({
  replies,
  locked,
  record,
  apply,
}: {
  /** Replies to the transmission shown, oldest first (snapshot.supplier_responses entries). */
  replies: Data[];
  locked: boolean;
  record: (fields: Data) => Promise<boolean>;
  apply: (responseId: string, confirmedBy: string) => Promise<void>;
}) {
  const [date, setDate] = useState(today),
    [reference, setReference] = useState(''),
    [quantity, setQuantity] = useState(''),
    [decision, setDecision] = useState('accepted'),
    [reservations, setReservations] = useState(''),
    [values, setValues] = useState<Record<string, string>>({}),
    [confirmedBy, setConfirmedBy] = useState('');
  const latest = replies.at(-1);
  const count = Number(quantity);
  const invalidRule = REPLY_RULES.some((rule) => {
    const typed = (values[rule.key] ?? '').trim().replace(',', '.');
    return typed !== '' && !(Number(typed) > 0);
  });
  const ready =
    !!date &&
    !!reference.trim() &&
    Number.isInteger(count) &&
    count >= 1 &&
    (decision === 'accepted' || !!reservations.trim()) &&
    !invalidRule;
  async function submit() {
    const saved = await record({
      response_date: date,
      reference: reference.trim(),
      quantity: count,
      decision,
      reservations: reservations.trim(),
      confirmed_rules: confirmedRules(values),
    });
    if (saved) {
      setReference('');
      setQuantity('');
      setReservations('');
      setValues({});
    }
  }
  return (
    <div className="supplier-response">
      {latest && (
        <div role="status" data-supplier-decision={latest.decision}>
          <p>
            {latest.supplier}, réponse du {latest.response_date}, réf. {latest.reference} :{' '}
            <strong>{DECISIONS[latest.decision].toLowerCase()}</strong> pour {latest.quantity} pièce(s).
            {latest.reservations && ` ${latest.decision === 'refused' ? 'Motif' : 'Réserves'} : ${latest.reservations}`}
          </p>
          {!latest.current && (
            <p className="helper">Le dossier a changé depuis l’envoi : cette réponse ne vaut plus pour lui.</p>
          )}
          {latest.rules_pending.length > 0 ? (
            <form
              className="delivery-declaration"
              onSubmit={(e) => {
                e.preventDefault();
                void apply(latest.id, confirmedBy.trim());
              }}
            >
              <p className="helper">
                {latest.rules_pending.length} règle(s) confirmée(s) par l’atelier, pas encore dans le profil atelier.
                Les reporter relance l’analyse : l’accord reste attaché au dossier envoyé et ne couvrira pas la nouvelle
                version.
              </p>
              <label>
                Validé par
                <input
                  value={confirmedBy}
                  maxLength={120}
                  required
                  disabled={locked}
                  onChange={(e) => setConfirmedBy(e.target.value)}
                />
              </label>
              <button type="submit" disabled={locked || !confirmedBy.trim()}>
                <ActionIcon name="save" />
                Reporter au profil atelier
              </button>
            </form>
          ) : (
            latest.rules_applied.length > 0 && (
              <p className="helper">{latest.rules_applied.length} règle(s) reportée(s) au profil atelier.</p>
            )
          )}
        </div>
      )}
      <details open={!latest}>
        <summary>{latest ? 'Enregistrer une nouvelle réponse' : 'Enregistrer la réponse de l’atelier'}</summary>
        <form
          className="supplier-response-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (ready) void submit();
          }}
        >
          <label>
            Date de la réponse
            <input
              type="date"
              value={date}
              max={today()}
              required
              disabled={locked}
              onChange={(e) => setDate(e.target.value)}
            />
          </label>
          <label>
            Référence
            <input
              value={reference}
              maxLength={120}
              required
              disabled={locked}
              onChange={(e) => setReference(e.target.value)}
              placeholder="Devis ou courriel"
            />
          </label>
          <label>
            Quantité
            <input
              type="number"
              min={1}
              step={1}
              value={quantity}
              required
              disabled={locked}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <label>
            Décision
            <select value={decision} disabled={locked} onChange={(e) => setDecision(e.target.value)}>
              {Object.entries(DECISIONS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="supplier-response-wide">
            {decision === 'refused' ? 'Motif du refus' : 'Réserves'}
            <textarea
              value={reservations}
              maxLength={2000}
              required={decision !== 'accepted'}
              disabled={locked}
              onChange={(e) => setReservations(e.target.value)}
            />
          </label>
          <fieldset className="supplier-response-wide">
            <legend>Règles confirmées par l’atelier (laisser vide si non précisé)</legend>
            {REPLY_RULES.map((rule) => (
              <label key={rule.key}>
                {rule.label} ({UNIT_LABELS[rule.unit]})
                <input
                  inputMode="decimal"
                  value={values[rule.key] ?? ''}
                  disabled={locked}
                  onChange={(e) => setValues({ ...values, [rule.key]: e.target.value })}
                />
              </label>
            ))}
          </fieldset>
          <button type="submit" disabled={locked || !ready}>
            <ActionIcon name="save" />
            Enregistrer la réponse
          </button>
          <p className="helper">
            La réponse ne vaut que pour la révision envoyée. Les règles confirmées n’entrent au profil atelier qu’après
            votre validation.
          </p>
        </form>
      </details>
    </div>
  );
}
