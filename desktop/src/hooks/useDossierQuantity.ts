import { useMemo, useRef, useState } from 'react';
import { loadQuantity, saveQuantity, type QuantityCopy } from '../dossierDraft';
import { preferencesStorage } from '../services/preferencesStore';

/** Per-project recovery copy. No project write or export is performed here. */
export function useDossierQuantity(path: string | undefined) {
  const copies = useRef(new Map<string, QuantityCopy>());
  const [, render] = useState(0);
  const loaded = useMemo(() => (path ? loadQuantity(path, preferencesStorage) : null), [path]);
  const current = path ? (copies.current.get(path) ?? loaded) : null;
  function setQuantity(value: number) {
    if (!path || !loaded) return;
    const next = saveQuantity(path, value, copies.current.get(path) ?? loaded, preferencesStorage);
    copies.current.set(path, next);
    render((revision) => revision + 1);
  }
  return { quantity: current?.value ?? 1, issue: current?.issue ?? '', setQuantity };
}
