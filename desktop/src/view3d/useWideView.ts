import { useEffect, useLayoutEffect, type RefObject } from 'react';

/** The page can lift an element over everything else without moving it in the document, which would rebuild its canvas. */
export const canWiden = typeof HTMLElement !== 'undefined' && 'showPopover' in HTMLElement.prototype;

/** Shows `view` over the whole window while `wide`: the rest of the page waits, and Escape comes back to it. */
export function useWideView(view: RefObject<HTMLElement | null>, wide: boolean, leave: () => void) {
  useLayoutEffect(() => {
    const element = view.current;
    if (!wide || !element) return;
    const covered: Element[] = [];
    for (let node: Element = element; node.parentElement && node !== document.body; node = node.parentElement)
      for (const sibling of node.parentElement.children)
        if (sibling !== node && !sibling.hasAttribute('inert')) {
          sibling.setAttribute('inert', '');
          covered.push(sibling);
        }
    element.setAttribute('popover', 'manual');
    element.showPopover();
    return () => {
      element.removeAttribute('popover');
      for (const sibling of covered) sibling.removeAttribute('inert');
    };
  }, [wide]);
  useEffect(() => {
    if (!wide) return;
    const key = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      event.stopPropagation();
      leave();
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  }, [wide]);
}
