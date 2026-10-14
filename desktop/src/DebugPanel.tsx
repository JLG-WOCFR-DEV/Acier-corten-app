import { copyText } from './services/browserFiles';
import { errorMessage } from './actionableError';
import { isNativeDesktop as isTauri, setWebviewZoom } from './services/desktopService';
import { useEffect, useState } from 'react';
import { currentDebug, formatDebug, subscribeDebug, type DebugEvent } from './debugLog';

export default function DebugPanel({ onClose }: { onClose: () => void }) {
  const readViewport = () => ({
    width: window.innerWidth,
    height: window.innerHeight,
    density: window.devicePixelRatio,
    horizontalOverflow: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
  });
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const refresh = () => setViewport(readViewport());
    window.addEventListener('resize', refresh);
    return () => window.removeEventListener('resize', refresh);
  }, []);
  const [zoomError, setZoomError] = useState('');
  async function zoom(value: number) {
    try {
      await setWebviewZoom(value);
      setZoomError('');
      setViewport(readViewport());
    } catch (error) {
      setZoomError(errorMessage(error));
    }
  }
  const [rows, setRows] = useState<DebugEvent[]>(currentDebug);
  const [copyError, setCopyError] = useState('');
  useEffect(() => subscribeDebug(setRows), []);
  async function copy() {
    const text = formatDebug(rows);
    try {
      await copyText(text);
      setCopyError('');
    } catch (error) {
      setCopyError(errorMessage(error));
    }
  }
  return (
    <aside className="debug-panel" aria-label="Journal de débogage">
      <header>
        <strong>Journal de débogage</strong>
        <span>
          {rows.length} ligne{rows.length > 1 ? 's' : ''}
        </span>
        <button onClick={copy}>Copier</button>
        <button onClick={onClose}>Fermer</button>
      </header>
      {copyError && <p role="alert">{copyError}</p>}
      <p>
        Les opérations du worker et le rendu 3D. Avec <code>ACIER_CORTEN_DEBUG</code>, la même cause d’échec est aussi
        écrite dans le fichier indiqué.
      </p>
      <p aria-label="Mesures de la fenêtre">
        Viewport CSS : {viewport.width} × {viewport.height} px · densité : {viewport.density} · débordement horizontal :{' '}
        {viewport.horizontalOverflow} px
      </p>
      <p>Zoom de l’interface : Ctrl / ⌘ + = pour agrandir, − pour réduire.</p>
      {isTauri() && (
        <div className="action-pair">
          <button onClick={() => void zoom(1)}>Taille réelle (100 %)</button>
          <button onClick={() => void zoom(2)}>Agrandir à 200 %</button>
        </div>
      )}
      {zoomError && <p role="alert">Zoom indisponible : {zoomError}</p>}
      <ol>
        {rows.length === 0 && <li>Aucune trace pour l’instant.</li>}
        {rows.map((row, index) => (
          <li key={`${row.at}-${index}`} data-level={row.level}>
            <time>{row.at.slice(11, 19)}</time> {row.text}
          </li>
        ))}
      </ol>
    </aside>
  );
}
