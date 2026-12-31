import { comparedPair, signedDelta, type ComparedRow } from './signedDelta';

/** Two measures of the same thing, their signed difference, and where they come from. */
export default function ComparedValues({
  caption,
  names,
  rows,
}: {
  caption: string;
  names: readonly [string, string];
  rows: readonly ComparedRow[];
}) {
  return (
    <div className="compared-values" tabIndex={0} role="region" aria-label={caption}>
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Grandeur</th>
            {names.map((name) => (
              <th scope="col" key={name}>
                {name}
              </th>
            ))}
            <th scope="col">
              Écart ({names[1]} − {names[0]})
            </th>
            <th scope="col">Origine</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const delta = signedDelta(row.a, row.b, row.deltaUnit ?? row.unit);
            // Without a difference to read, each value keeps its own precision.
            const [a, b] = row.refusal
              ? [row.a, row.b].map((value) => comparedPair(value, value, row.unit, row.digits)[0])
              : comparedPair(row.a, row.b, row.unit, row.digits);
            return (
              <tr key={row.label} data-refused={row.refusal ? true : undefined}>
                <th scope="row">{row.label}</th>
                <td>{a}</td>
                <td>{b}</td>
                <td>
                  {row.refusal ? (
                    <>
                      <strong>Écart désactivé</strong>
                      <small>{row.refusal}</small>
                    </>
                  ) : delta === null ? (
                    '—'
                  ) : row.words && row.a !== row.b ? (
                    row.words(row.b! - row.a!)
                  ) : (
                    delta
                  )}
                </td>
                <td>{row.origin}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
