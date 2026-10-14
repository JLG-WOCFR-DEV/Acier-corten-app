import type { ReactNode } from 'react';
import type { Issue } from './actionableError';
export default function IssueNotice({
  issue,
  children,
  alert = false,
}: {
  issue: Issue | null;
  children?: ReactNode;
  alert?: boolean;
}) {
  if (!issue) return null;
  return (
    <section className="issue-notice" role={alert ? 'alert' : undefined} aria-label={issue.title}>
      <strong>{issue.title}</strong>
      {issue.consequence && <p>{issue.consequence}</p>}
      <p>{issue.next}</p>
      <details>
        <summary>Détails</summary>
        {(issue.code || issue.operation) && (
          <dl>
            {issue.code && (
              <>
                <dt>Code</dt>
                <dd>{issue.code}</dd>
              </>
            )}
            {issue.operation && (
              <>
                <dt>Action</dt>
                <dd>{issue.operation}</dd>
              </>
            )}
          </dl>
        )}
        <pre>{issue.detail}</pre>
        {issue.recordedAction && <p>{issue.recordedAction}</p>}
      </details>
      {children && <div className="issue-actions">{children}</div>}
    </section>
  );
}
