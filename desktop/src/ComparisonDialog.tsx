import './localProjects.css';
import { useState } from 'react';
import { Button } from './components/ui/button';
import { Dialog, DialogContent, DialogTitle } from './components/ui/dialog';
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
  const [paths, setPaths] = useState([initial ?? '', '']),
    [error, setError] = useState('');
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
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="max-h-11/12 w-11/12 overflow-y-auto sm:max-w-270">
        <DialogTitle>Comparateur côte à côte</DialogTitle>
        {paths.map((path, i) => (
          <p key={i}>
            <Button variant="outline" disabled={busy} onClick={() => void choose(i)}>
              Choisir le projet {i === 0 ? 'A' : 'B'}
            </Button>{' '}
            {path}
          </p>
        ))}
        {error && <p role="alert">{error}</p>}
        {paths[0] && paths[0] === paths[1] && <p>Choisissez deux projets distincts.</p>}
        {paths.every(Boolean) && paths[0] !== paths[1] && (
          <ProjectResultsComparison key={JSON.stringify(paths)} paths={paths} busy={busy} perform={perform} />
        )}
      </DialogContent>
    </Dialog>
  );
}
