export type QuantityCopy = { value: number; raw: string | null; unreadable: boolean; issue: string };
export type QuantityStore = { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void };
export const quantityKey = (path: string) => 'oxypanel.dossier-quantity:' + path;

export function loadQuantity(path: string, store: QuantityStore): QuantityCopy {
  let raw: string | null = null;
  try {
    raw = store.getItem(quantityKey(path));
    if (raw === null) return { value: 1, raw, unreadable: false, issue: '' };
    if (raw.length > 256) throw Error();
    const copy: unknown = JSON.parse(raw);
    if (
      typeof copy !== 'object' ||
      copy === null ||
      !('schema_version' in copy) ||
      copy.schema_version !== 1 ||
      !('quantity' in copy) ||
      !(copy.quantity === null || (typeof copy.quantity === 'number' && Number.isFinite(copy.quantity)))
    )
      throw Error();
    return { value: copy.quantity === null ? Number.NaN : copy.quantity, raw, unreadable: false, issue: '' };
  } catch {
    return { value: 1, raw, unreadable: true, issue: 'Quantité locale non récupérée. La copie reste conservée.' };
  }
}

export function saveQuantity(path: string, value: number, copy: QuantityCopy, store: QuantityStore): QuantityCopy {
  try {
    if (copy.unreadable)
      return {
        ...copy,
        value,
        issue: 'La copie locale est illisible. Votre nouvelle quantité reste affichée pour cette session.',
      };
    if (store.getItem(quantityKey(path)) !== copy.raw)
      return {
        ...copy,
        value,
        issue:
          'La quantité a changé dans une autre fenêtre. Votre saisie reste affichée ; rouvrez le projet pour récupérer la copie locale.',
      };
    const raw = JSON.stringify({ schema_version: 1, quantity: Number.isFinite(value) ? value : null });
    store.setItem(quantityKey(path), raw);
    return { value, raw, unreadable: false, issue: '' };
  } catch {
    return {
      ...copy,
      value,
      issue: 'Quantité conservée pour cette session. La copie locale n’a pas pu être enregistrée.',
    };
  }
}
