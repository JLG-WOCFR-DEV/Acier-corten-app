// Simulated display errors: one part of the window, then the window itself.
import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import ScreenBoundary from '../src/ScreenBoundary';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

function Broken({ label }: { label: string }): React.ReactNode {
  if (!(window as { repaired?: boolean }).repaired) throw new TypeError(label);
  return <p role="status">Partie rétablie</p>;
}
function Fixture() {
  const [step, setStep] = useState('motif'),
    [stopped, setStopped] = useState(false),
    [quantity, setQuantity] = useState('1');
  if (stopped) return <Broken label="fenêtre interrompue" />;
  return (
    <main className="app" style={{ padding: 24 }}>
      <nav aria-label="Étapes">
        <button onClick={() => setStep('motif')}>Motif</button>
        <button onClick={() => setStep('dossier')}>Dossier</button>
        <button onClick={() => setStopped(true)}>Tout interrompre</button>
      </nav>
      <label>
        Quantité <input value={quantity} onChange={(e) => setQuantity(e.target.value)} />
      </label>
      <ScreenBoundary shows={step}>
        {step === 'dossier' ? <Broken label="partie interrompue" /> : <p role="status">Motif affiché</p>}
      </ScreenBoundary>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <ScreenBoundary whole>
    <Fixture />
  </ScreenBoundary>,
);
