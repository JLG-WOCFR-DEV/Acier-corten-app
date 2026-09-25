import type {ReactNode} from 'react';
import type {Issue} from './actionableError';

export default function IssueNotice({issue,children,alert=false}:{issue:Issue|null;children?:ReactNode;alert?:boolean}) {
  if(!issue)return null;
  return <section className="issue-notice" role={alert?'alert':undefined} aria-label={issue.title}>
    <strong>{issue.title}</strong><p>{issue.consequence}</p><p>{issue.next}</p>
    <details><summary>Cause et détail technique</summary><pre>{issue.detail}</pre></details>
    {children&&<div className="issue-actions">{children}</div>}
  </section>;
}
