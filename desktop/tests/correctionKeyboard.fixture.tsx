import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import CorrectionOverlay from '../src/CorrectionOverlay';

export const fixtureControl = { commits: [] as Record<string, unknown>[] };
const previewTransport = {
  request: () => new Promise<Record<string, unknown>>(() => {}),
  cancel: async () => ({ status: 'already_finished' }),
  listen: async () => () => {},
};
function Fixture() {
  const [points, setPoints] = useState({ x: 10, y: 10, x2: 40, y2: 40, width: 8, radius: 30, amount: 3 });
  const [path, setPath] = useState('A');
  const [busy, setBusy] = useState(false);
  return (
    <main>
      <button onClick={() => setPath(path === 'A' ? 'B' : 'A')}>Changer de projet</button>
      <button onClick={() => setPoints((value) => ({ ...value, width: value.width + 1 }))}>Changer la largeur</button>
      <button onClick={() => setBusy((value) => !value)}>Basculer occupé</button>
      <CorrectionOverlay
        width={100}
        height={100}
        panel={1}
        path={path}
        revision="R1"
        previewTransport={previewTransport}
        correction="bridge"
        points={points}
        bridgeWidth={points.width}
        radius={points.radius}
        amount={points.amount}
        native={true}
        busy={busy}
        onPreview={() => {}}
        onCommit={(value) => fixtureControl.commits.push(value)}
        onPoints={(value) => setPoints((previous) => ({ ...previous, ...value }))}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
