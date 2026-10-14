import IssueNotice from './IssueNotice';
import { operationIssue } from './actionableError';
import { useEffect, useRef, useState } from 'react';
import './projectVariantDialog.css';

export default function ProjectVariantDialog({
  name,
  busy,
  error,
  onCreate,
  onClose,
}: {
  name: string;
  busy: boolean;
  error: string;
  onCreate: (name: string) => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [value, setValue] = useState(name.slice(0, 108) + ' — variante');
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className="project-variant-dialog"
      aria-labelledby="project-variant-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!busy && value.trim()) onCreate(value.trim());
        }}
      >
        <h2 id="project-variant-title">Créer une variante indépendante</h2>
        <p>La copie conserve le motif, les réglages, les corrections et l’historique dans la bibliothèque locale.</p>
        <label>
          Nom de la variante
          <input
            autoFocus
            required
            maxLength={120}
            value={value}
            disabled={busy}
            onChange={(event) => setValue(event.target.value)}
          />
        </label>
        <p>
          Les résultats copiés restent liés aux réglages qui les ont produits. Après modification, analysez ou calculez
          la nouvelle configuration.
        </p>
        {error && <IssueNotice alert issue={operationIssue(error)} />}
        <div>
          <button type="button" disabled={busy} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={busy || !value.trim()}>
            {busy ? 'Copie en cours…' : 'Créer la variante'}
          </button>
        </div>
      </form>
    </dialog>
  );
}
