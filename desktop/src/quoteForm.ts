import { numberFieldText } from './decimalComma';
import { quoteLines, type quoteStates } from './services/contracts/sheetLot';

export const LINE_LABELS: Record<(typeof quoteLines)[number], string> = {
  fixed: 'Frais fixes',
  material: 'Matière',
  cutting: 'Découpe',
  finish: 'Finition',
  transport: 'Transport',
};
export type QuoteLineEntry = { state: (typeof quoteStates)[number]; amount: string };
export type QuoteEntry = {
  supplier: string;
  reference: string;
  received_on: string;
  currency: string;
  tax: string;
  total: string;
  sheets: string;
  note: string;
  lines: Record<(typeof quoteLines)[number], QuoteLineEntry>;
};
export const emptyQuote = (day: string): QuoteEntry => ({
  supplier: '',
  reference: '',
  received_on: day,
  currency: 'EUR',
  tax: 'excluded',
  total: '',
  sheets: '',
  note: '',
  lines: Object.fromEntries(quoteLines.map((key) => [key, { state: 'unknown', amount: '' }])) as QuoteEntry['lines'],
});

/** The quote as typed. An empty amount stays null: nothing is worked out from the others. */
export function readQuote(entry: QuoteEntry) {
  const amount = (typed: string) => (typed.trim() ? Number(numberFieldText(typed)) : null);
  const unreadable = (value: number | null) => value !== null && !(value >= 0);
  const total = amount(entry.total),
    sheets = amount(entry.sheets);
  const lines = Object.fromEntries(
    quoteLines.map((key) => {
      const line = entry.lines[key];
      return [key, { state: line.state, amount: line.state === 'included' ? amount(line.amount) : null }];
    }),
  );
  const wrong = quoteLines.find((key) => unreadable(lines[key].amount));
  let issue = '';
  if (wrong) issue = `${LINE_LABELS[wrong]} : montant illisible.`;
  else if (unreadable(total)) issue = 'Total illisible.';
  else if (sheets !== null && !(Number.isInteger(sheets) && sheets > 0)) issue = 'Nombre de tôles : entier attendu.';
  else if (total === null && quoteLines.every((key) => lines[key].amount === null))
    issue = 'Indiquez au moins le total ou le montant d’un poste.';
  return {
    issue,
    quote: {
      supplier: entry.supplier.trim(),
      reference: entry.reference.trim(),
      received_on: entry.received_on,
      currency: entry.currency,
      tax: entry.tax,
      lines,
      total,
      sheets,
      note: entry.note.trim(),
    },
  };
}
