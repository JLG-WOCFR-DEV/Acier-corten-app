import './cuttingPrompt.css';
import './localProjects.css';
import { useEffect, useRef, useState } from 'react';
import { openDialog } from './services/desktopService';
import ProjectResultsComparison from './ProjectResultsComparison';
import type { Data } from './workbench/types';
export default function ComparisonDialog({
  initial,
  busy,
  perform,
  onClose,
}: {
  initial?: string;
  busy: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [paths, setPaths] = useState([initial ?? '', '']),
    [error, setError] = useState('');
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  async function choose(i: number) {
    try {
      const path = await openDialog({
        directory: true,
        multiple: false,
        title: 'Choisir le projet ' + (i === 0 ? 'A' : 'B'),
      });
      if (typeof path === 'string') {
        setPaths((current) => current.map((v, j) => (i === j ? path : v)));
        setError('');
      }
    } catch (e) {
      setError(String(e));
    }
  }
  return (
    <dialog
      ref={ref}
      className="cutting-dialog"
      aria-label="Comparateur côte à côte"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <header>
        <h2>Comparateur côte à côte</h2>
        <button onClick={onClose}>Fermer</button>
      </header>
      {paths.map((path, i) => (
        <p key={i}>
          <button disabled={busy} onClick={() => void choose(i)}>
            Choisir le projet {i === 0 ? 'A' : 'B'}
          </button>{' '}
          {path}
        </p>
      ))}
      {error && <p role="alert">{error}</p>}
      {paths[0] && paths[0] === paths[1] && <p>Choisissez deux projets distincts.</p>}
      {paths.every(Boolean) && paths[0] !== paths[1] && (
        <ProjectResultsComparison key={JSON.stringify(paths)} paths={paths} busy={busy} perform={perform} />
      )}
    </dialog>
  );
}
