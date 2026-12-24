import { useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { emptyQuote, LINE_LABELS, readQuote, type QuoteEntry, type QuoteLineEntry } from './quoteForm';
import {
  quoteCurrencies,
  quoteLines,
  type SheetLotData,
  type SupplierQuoteRecordData,
} from './services/contracts/sheetLot';
import type { CouponRecordData } from './services/contracts/trialCoupon';
import { decimals, number } from './workbench/display';
import type { Data } from './workbench/types';
import './sheetLot.css';

const STOCK = {
  confirmed: 'Tôle confirmée par l’atelier',
  to_confirm: 'Format à confirmer par l’atelier',
  assumed: 'Hypothèse de l’application',
} as const;
const STATES = { included: 'Compris', excluded: 'Exclu', unknown: 'Inconnu' } as const;
const TAXES = { excluded: 'Hors taxes', included: 'Taxes comprises', unknown: 'Inconnu' } as const;
const ROTATIONS = {
  none: 'sans rotation',
  half_turn: 'demi-tour permis',
  quarter_turns: 'quarts de tour permis',
  free: 'rotation libre',
} as const;
const day = (value: string) => value.slice(0, 10).split('-').reverse().join('/');
const size = (sheet: { width_mm: number; height_mm: number }) =>
  `${number(sheet.width_mm, 6)} × ${number(sheet.height_mm, 6)} mm`;
const sheets = (count: number) => `${count} tôle${count > 1 ? 's' : ''}`;
const money = (amount: number | null, currency: string) =>
  amount === null
    ? 'inconnu'
    : `${amount.toLocaleString('fr-FR', { minimumFractionDigits: Number.isInteger(amount) ? 0 : 2, maximumFractionDigits: 2 })} ${currency}`;

/** The sheets as rectangles. An illustration of the count, never a cutting plan. */
function Placement({ mixed }: { mixed: NonNullable<SheetLotData['mixed']> }) {
  const shown = Math.min(mixed.sheets, 6);
  return (
    <div className="lot-sheets">
      {Array.from({ length: shown }, (_, i) => {
        const placed = mixed.placed.filter((row) => row.sheet === i + 1);
        return (
          <svg
            key={i}
            viewBox={`0 0 ${mixed.sheet.width_mm} ${mixed.sheet.height_mm}`}
            role="img"
            aria-label={`Tôle ${i + 1} : ${placed.map((row) => row.id).join(', ')}`}
          >
            <rect className="lot-sheet" width={mixed.sheet.width_mm} height={mixed.sheet.height_mm} />
            {placed.map((row) => (
              <g key={`${row.id}-${row.copy}`}>
                <rect className="lot-piece" x={row.x_mm} y={row.y_mm} width={row.width_mm} height={row.height_mm} />
                <text
                  x={row.x_mm + row.width_mm / 2}
                  y={row.y_mm + row.height_mm / 2}
                  fontSize={Math.min(row.width_mm, row.height_mm, 400) / 3}
                >
                  {row.id}
                </text>
              </g>
            ))}
          </svg>
        );
      })}
      {mixed.sheets > shown && <p className="helper">{mixed.sheets - shown} autre(s) tôle(s) non dessinée(s).</p>}
    </div>
  );
}

function QuoteForm({ disabled, record }: { disabled: boolean; record: (quote: Data) => Promise<boolean> }) {
  const today = new Date().toISOString().slice(0, 10);
  const [entry, setEntry] = useState<QuoteEntry>(() => emptyQuote(today)),
    [issue, setIssue] = useState('');
  const edit = (change: Partial<QuoteEntry>) => setEntry((held) => ({ ...held, ...change }));
  const line = (key: (typeof quoteLines)[number], change: Partial<QuoteLineEntry>) =>
    setEntry((held) => ({ ...held, lines: { ...held.lines, [key]: { ...held.lines[key], ...change } } }));
  async function submit() {
    const read = readQuote(entry);
    setIssue(read.issue);
    if (read.issue) return;
    if (await record(read.quote)) setEntry(emptyQuote(today));
    else setIssue('Devis non enregistré. Votre saisie est conservée.');
  }
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <div className="lot-fields">
        <label>
          Fournisseur
          <input value={entry.supplier} maxLength={120} required onChange={(e) => edit({ supplier: e.target.value })} />
        </label>
        <label>
          Référence du devis
          <input
            value={entry.reference}
            maxLength={120}
            required
            onChange={(e) => edit({ reference: e.target.value })}
          />
        </label>
        <label>
          Date du devis
          <input
            type="date"
            value={entry.received_on}
            max={today}
            required
            onChange={(e) => edit({ received_on: e.target.value })}
          />
        </label>
        <label>
          Monnaie
          <select value={entry.currency} onChange={(e) => edit({ currency: e.target.value })}>
            {quoteCurrencies.map((code) => (
              <option key={code}>{code}</option>
            ))}
          </select>
        </label>
        <label>
          Taxes
          <select value={entry.tax} onChange={(e) => edit({ tax: e.target.value })}>
            {Object.entries(TAXES).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Total
          <input inputMode="decimal" value={entry.total} onChange={(e) => edit({ total: e.target.value })} />
        </label>
        <label>
          Tôles annoncées
          <input inputMode="numeric" value={entry.sheets} onChange={(e) => edit({ sheets: e.target.value })} />
        </label>
      </div>
      <fieldset>
        <legend>Ce que le prix comprend</legend>
        <p className="helper">Laissez « Inconnu » ce que le devis ne dit pas.</p>
        {quoteLines.map((key) => (
          <div className="lot-line" key={key}>
            <span>{LINE_LABELS[key]}</span>
            <select
              aria-label={`${LINE_LABELS[key]}, compris ou non`}
              value={entry.lines[key].state}
              onChange={(e) => line(key, { state: e.target.value as QuoteLineEntry['state'] })}
            >
              {Object.entries(STATES).map(([state, label]) => (
                <option key={state} value={state}>
                  {label}
                </option>
              ))}
            </select>
            <input
              inputMode="decimal"
              aria-label={`${LINE_LABELS[key]}, montant si indiqué`}
              placeholder="Montant si indiqué"
              disabled={entry.lines[key].state !== 'included'}
              value={entry.lines[key].state === 'included' ? entry.lines[key].amount : ''}
              onChange={(e) => line(key, { amount: e.target.value })}
            />
          </div>
        ))}
      </fieldset>
      <label className="lot-note">
        Remarque
        <input value={entry.note} maxLength={1000} onChange={(e) => edit({ note: e.target.value })} />
      </label>
      {issue && <p role="alert">{issue}</p>}
      <button type="submit" disabled={disabled}>
        <ActionIcon name="save" />
        Enregistrer ce devis
      </button>
    </form>
  );
}

/** Sheets, totals and returned prices of one lot, each beside what is still unknown. */
export default function SheetLot({
  path,
  revision,
  basis,
  coupons,
  quotes,
  quantitiesPending = false,
  busy,
  unsaved,
  perform,
}: {
  path: string;
  revision: string | null;
  /** What the lot reads besides the analysis, such as the saved quantities: a count holds for one of these. */
  basis: string;
  coupons: readonly CouponRecordData[];
  quotes: readonly SupplierQuoteRecordData[];
  /** Quantities typed in the dossier and not saved: this count reads the saved ones. */
  quantitiesPending?: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [couponId, setCouponId] = useState(''),
    [lot, setLot] = useState<SheetLotData | null>(null),
    [counted, setCounted] = useState(''),
    [issue, setIssue] = useState('');
  const locked = busy || unsaved || !revision;
  // Figures counted before a new analysis or new quantities are never shown as today's.
  const current = !!lot && lot.revision === revision && counted === basis;
  const shown = current && !unsaved ? lot : null;
  async function count(coupon = couponId) {
    setIssue('');
    const answer = await perform({ operation: 'describe_sheet_lot', path, coupon_id: coupon || null });
    if (answer) {
      setLot(answer as SheetLotData);
      setCounted(basis);
    } else setIssue('Tôles non comptées. Réessayez.');
    return !!answer;
  }
  const standing = new Map(shown?.quotes.entries.map((row) => [row.id, row]));
  const comparison = shown?.quotes.comparison;
  const named = new Map(quotes.map((quote) => [quote.id, quote]));
  return (
    <section className="sheet-lot" aria-labelledby="lot-title">
      <h2 id="lot-title">Tôles et devis</h2>
      <p className="helper">
        Combien de tôles pour ces panneaux, et ce que les ateliers ont répondu. Les champs absents restent inconnus.
      </p>
      <div className="lot-fields">
        {coupons.length > 0 && (
          <label>
            Coupon découpé avec
            <select
              value={couponId}
              disabled={busy}
              onChange={(e) => {
                setCouponId(e.target.value);
                setLot(null);
              }}
            >
              <option value="">Aucun</option>
              {[...coupons].reverse().map((coupon) => (
                <option key={coupon.id} value={coupon.id}>
                  {coupon.archive_name}, {day(coupon.created_utc)}
                </option>
              ))}
            </select>
          </label>
        )}
        <button type="button" disabled={locked} onClick={() => void count()}>
          <ActionIcon name="layers" />
          {shown ? 'Recompter les tôles' : 'Compter les tôles'}
        </button>
      </div>
      {quantitiesPending && (
        <p className="helper">Les quantités du dossier ne sont pas enregistrées. Le compte ne les lit pas encore.</p>
      )}
      {unsaved && <p className="helper">Enregistrez et analysez le panneau avant de compter les tôles.</p>}
      {lot && !current && !unsaved && (
        <p className="helper">Le dossier a changé depuis le dernier compte. Comptez de nouveau les tôles.</p>
      )}
      {issue && <p role="alert">{issue}</p>}
      {shown && (
        <div>
          <dl className="lot-figures">
            <div>
              <dt>Un type de pièce par tôle</dt>
              <dd>
                {shown.nominal.sheets === null
                  ? `Format trop petit pour ${shown.nominal.missing.join(', ')}`
                  : sheets(shown.nominal.sheets)}
                <small>Estimation du devis, sans marge ni espacement.</small>
              </dd>
            </div>
            <div>
              <dt>Pièces mélangées</dt>
              <dd>
                {!shown.mixed || !shown.rule
                  ? 'Non calculé'
                  : shown.mixed.complete
                    ? `${sheets(shown.mixed.sheets)} de ${size(shown.mixed.sheet)}`
                    : `Incomplet : ${shown.mixed.missing.length} pièce(s) ne tiennent pas`}
                <small>
                  {shown.rule
                    ? `${decimals(shown.rule.gap_mm, 1)} mm entre les pièces, ${decimals(shown.rule.edge_mm, 1)} mm au bord${
                        shown.rule.edges_deducted ? ' (rive déjà déduite du format)' : ''
                      }, ${ROTATIONS[shown.rule.rotations]}. ${
                        shown.rule.status === 'confirmed' ? 'Distances confirmées.' : 'Distances provisoires.'
                      }`
                    : 'Il manque des distances de l’atelier.'}
                </small>
              </dd>
            </div>
            <div>
              <dt>Panneaux</dt>
              <dd>
                {decimals(shown.totals.mass_kg, 1)} kg · {decimals(shown.totals.cut_length_mm / 1000, 1)} m de coupe ·{' '}
                {shown.totals.piercings} amorçages estimés
                <small>
                  Le plus lourd pèse {decimals(shown.totals.heaviest_kg, 1)} kg, repère de manutention{' '}
                  {decimals(shown.totals.handling_limit_kg, 0)} kg{' '}
                  {shown.totals.handling_status === 'confirmed' ? 'confirmé' : 'provisoire'}.
                </small>
              </dd>
            </div>
            <div>
              <dt>Tôle</dt>
              <dd>
                {STOCK[shown.stock.status]}
                <small>
                  {shown.stock.reference ? `${shown.stock.reference}, ` : ''}
                  {shown.stock.source}
                  {shown.stock.date && `, ${day(shown.stock.date)}`}. {shown.stock.sheets.map(size).join(' ; ')}
                </small>
              </dd>
            </div>
          </dl>
          {shown.unknown.length > 0 && (
            <>
              <h3>Encore inconnu</h3>
              <ul>
                {shown.unknown.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </>
          )}
          {shown.mixed && shown.mixed.placed.length > 0 && (
            <details>
              <summary>Voir le placement</summary>
              <Placement mixed={shown.mixed} />
              <p className="helper">{shown.note}</p>
            </details>
          )}
          <details>
            <summary>Enregistrer un devis pour ce lot</summary>
            {shown.quantities_known ? (
              <QuoteForm
                disabled={locked}
                record={async (quote) => {
                  const saved = !!(await perform({
                    operation: 'record_supplier_quote',
                    path,
                    coupon_id: shown.coupon_id,
                    expected_lot_sha256: shown.sha256,
                    quote,
                  }));
                  if (saved) await count();
                  return saved;
                }}
              />
            ) : (
              <p className="helper">Enregistrez d’abord les quantités du dossier : un prix vaut pour des quantités.</p>
            )}
          </details>
        </div>
      )}
      {quotes.length > 0 && (
        <div className="lot-quotes">
          <h3>Devis reçus</h3>
          <table>
            <thead>
              <tr>
                <th scope="col">Devis</th>
                <th scope="col">Lot chiffré</th>
                <th scope="col">Prix</th>
              </tr>
            </thead>
            <tbody>
              {[...quotes].reverse().map((quote) => {
                const state = standing.get(quote.id);
                return (
                  <tr key={quote.id}>
                    <th scope="row">
                      {quote.supplier}
                      <small>
                        {quote.reference}, {day(quote.received_on)}
                      </small>
                    </th>
                    <td>
                      {quote.pieces.map((piece) => `${piece.quantity} × ${piece.id}`).join(', ')}
                      <small>
                        {!state
                          ? 'Comptez les tôles pour savoir s’il vaut encore.'
                          : state.current
                            ? 'Vaut pour le lot actuel.'
                            : `Ancien lot. Changé depuis : ${state.changed.join(', ')}.`}
                      </small>
                    </td>
                    <td>
                      {money(quote.total, quote.currency)} · {TAXES[quote.tax].toLowerCase()}
                      <small>
                        {quoteLines
                          .map((key) => {
                            const { state: held, amount } = quote.lines[key];
                            return `${LINE_LABELS[key]} : ${amount === null ? STATES[held].toLowerCase() : money(amount, quote.currency)}`;
                          })
                          .join(' · ')}
                      </small>
                      <small>
                        Tôles annoncées : {quote.sheets ?? 'inconnu'}, estimées le {day(quote.recorded_utc)} :{' '}
                        {quote.estimate.mixed_sheets ?? quote.estimate.nominal_sheets ?? 'inconnu'}
                      </small>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {comparison && (
            <div role="status">
              <h3>Comparaison</h3>
              {comparison.reason && <p>{comparison.reason}</p>}
              {comparison.basis && (
                <>
                  <p className="helper">Porte sur : {comparison.lines.map((key) => LINE_LABELS[key]).join(', ')}.</p>
                  <ul>
                    {comparison.amounts.map((row) => (
                      <li key={row.id}>
                        {named.get(row.id)?.supplier}, {named.get(row.id)?.reference} :{' '}
                        {money(row.amount, named.get(row.id)?.currency ?? '')}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
