import { useEffect, useId, useRef, useState } from 'react';
import { type Command, filterCommands } from './commands';

export default function CommandPalette({
  commands,
  onRun,
  onClose,
}: {
  commands: Command[];
  onRun: (id: string) => void;
  onClose: () => void;
}) {
  const [query, setQuery] = useState(''),
    [index, setIndex] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const selected = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const listId = useId(),
    helpId = useId();
  const matches = filterCommands(commands, query);
  const chosen = matches[Math.max(0, Math.min(index, matches.length - 1))];
  useEffect(() => {
    const element = dialog.current;
    const previous = document.activeElement as HTMLElement | null;
    element?.showModal();
    input.current?.focus();
    return () => {
      element?.close();
      previous?.focus();
    };
  }, []);
  useEffect(() => {
    selected.current?.scrollIntoView({ block: 'nearest' });
  }, [chosen?.id, query]);
  useEffect(() => {
    const observer = new ResizeObserver(() => selected.current?.scrollIntoView({ block: 'nearest' }));
    if (list.current) observer.observe(list.current);
    return () => observer.disconnect();
  }, []);
  function run(command: Command | undefined) {
    if (!command?.enabled) return;
    onClose();
    onRun(command.id);
  }
  return (
    <dialog
      ref={dialog}
      aria-label="Commandes"
      className="palette command-dialog"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onKeyDown={(event) => {
        if (event.key !== 'Tab') return;
        const targets = [
          ...event.currentTarget.querySelectorAll<HTMLElement>('input,button:not(:disabled):not([tabindex="-1"])'),
        ].filter((element) => element.getClientRects().length);
        const first = targets[0],
          last = targets.at(-1);
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        }
        if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          const box = event.currentTarget.getBoundingClientRect();
          if (
            event.clientX < box.left ||
            event.clientX > box.right ||
            event.clientY < box.top ||
            event.clientY > box.bottom
          )
            onClose();
        }
      }}
    >
      <input
        ref={input}
        role="combobox"
        aria-label="Rechercher une commande"
        aria-autocomplete="list"
        aria-expanded="true"
        aria-controls={listId}
        aria-describedby={helpId}
        aria-activedescendant={chosen ? `${listId}-${chosen.id}` : undefined}
        placeholder="Rechercher une action"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setIndex(0);
        }}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            setIndex((value) => Math.max(0, Math.min(matches.length - 1, value + 1)));
          }
          if (event.key === 'ArrowUp') {
            event.preventDefault();
            setIndex((value) => Math.max(0, value - 1));
          }
          if (event.key === 'Enter') {
            event.preventDefault();
            run(chosen);
          }
          if (event.key === 'Escape') {
            event.preventDefault();
            onClose();
          }
        }}
      />
      <p id={helpId} className="command-help">
        Flèches pour parcourir · Entrée pour exécuter · Échap pour fermer
      </p>
      {matches.length === 0 && <p role="status">Aucune commande</p>}
      <ul ref={list} id={listId} tabIndex={-1} role="listbox" aria-label="Commandes disponibles">
        {matches.map((command) => (
          <li key={command.id} role="presentation">
            <button
              id={`${listId}-${command.id}`}
              ref={command === chosen ? selected : undefined}
              role="option"
              aria-selected={command === chosen}
              aria-disabled={!command.enabled}
              tabIndex={-1}
              disabled={!command.enabled}
              className={command === chosen ? 'selected' : ''}
              onClick={() => run(command)}
            >
              <span>{command.label}</span>
              {command.shortcut && <small>{command.shortcut}</small>}
              {!command.enabled && <em>{command.reason}</em>}
            </button>
          </li>
        ))}
      </ul>
      <button className="dialog-close" onClick={onClose}>
        Fermer
      </button>
    </dialog>
  );
}
