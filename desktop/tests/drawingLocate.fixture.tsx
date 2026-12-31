import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import DrawingCanvas from '../src/DrawingCanvas';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

type Finding = { code: string; position_mm: number[] };
const FINDINGS: Finding[] = [
  { code: 'THIN_METAL', position_mm: [30, 40] },
  { code: 'CLOSE_CUTS', position_mm: [150, 260] },
];
const nothing = () => {};
/** The drawing above its list, as in a narrow window or a large interface. */
function Fixture() {
  const [selection, setSelection] = useState<{ value: Finding; reveal?: boolean } | null>(null);
  return (
    <main style={{ height: 'auto', display: 'block' }}>
      <DrawingCanvas
        width={200}
        height={300}
        panel={1}
        findings={FINDINGS}
        onFinding={(finding) => setSelection(finding && { value: finding as Finding })}
        selectedFinding={selection?.value}
        locateRequest={selection?.reveal ? selection : null}
        correctionOverlay={() => null}
        correctionsActive={false}
        onLeaveCorrection={nothing}
        actions={{
          bridgeActive: false,
          bridgeReason: '',
          undoReason: '',
          redoReason: '',
          onBridge: nothing,
          onUndo: nothing,
          onRedo: nothing,
          exportState: { ready: false, reason: 'Recette' } as never,
          exportPanel: async () => {},
          onDossier: nothing,
        }}
      >
        <div className="metal-preview" />
      </DrawingCanvas>
      <div style={{ height: '150vh' }} />
      <aside className="inspection">
        {FINDINGS.map((finding) => (
          <button
            key={finding.code}
            className={'finding ' + (selection?.value === finding ? 'focused' : '')}
            onClick={() => setSelection({ value: finding, reveal: true })}
          >
            Localiser {finding.code}
          </button>
        ))}
      </aside>
      <div style={{ height: '100vh' }} />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
