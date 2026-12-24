import { type AdaptedPanel, newFindings } from './formatAdaptation';

/** The findings the prepared copy would open with and the original does not have. */
export default function NewFindings({ row, mark }: { row: AdaptedPanel; mark?: string }) {
  const { broken, toExamine } = newFindings(row),
    of = mark ? `${mark} : ` : '';
  return (
    <>
      {[
        { title: `${of}enfreindrait une règle`, messages: broken, blocking: true },
        { title: `${of}nouveau, à examiner avec l’atelier`, messages: toExamine, blocking: false },
      ]
        .filter(({ messages }) => messages.length)
        .map(({ title, messages, blocking }) => (
          <div key={title} className="new-findings" data-blocking={blocking || undefined}>
            <strong>{title.charAt(0).toUpperCase() + title.slice(1)}</strong>
            <ul>
              {messages.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </div>
        ))}
    </>
  );
}
