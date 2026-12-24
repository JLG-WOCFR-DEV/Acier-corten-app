import type { ReactNode } from 'react';
import './liveNotice.css';

/** The end of an action, said by screen readers: the region is there before its text, which many of them require. */
export function LiveNotice({ children }: { children?: ReactNode }) {
  return (
    <div role="status" className="live-notice">
      {children ? <p>{children}</p> : null}
    </div>
  );
}
