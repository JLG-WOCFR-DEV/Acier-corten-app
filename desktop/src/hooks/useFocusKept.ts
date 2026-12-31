import { useLayoutEffect, useRef } from 'react';

/** A command disables itself while it runs, which drops the focus: hand it back when the task ends. */
export function useFocusKept(busy: boolean) {
  const left = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (busy) {
      const active = document.activeElement;
      left.current = active instanceof HTMLElement && active !== document.body ? active : null;
      return;
    }
    const element = left.current;
    left.current = null;
    // Focus taken elsewhere meanwhile, by the person or by a dialog, stays there.
    if (element?.isConnected && document.activeElement === document.body) element.focus({ preventScroll: true });
  }, [busy]);
}
