import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { StudyName } from './services/demoResources';
import App from './App';
import ScreenBoundary from './ScreenBoundary';
import StudyPreview from './StudyPreview';
import { installDecimalComma } from './decimalComma';

const TechnicalGuide = lazy(() => import('./guide/TechnicalGuide'));

function Root() {
  const [study, setStudy] = useState<StudyName | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const returnFocus = useRef<HTMLElement | null>(null);
  const active = !study && !guideOpen;

  useEffect(() => {
    if (active && returnFocus.current?.isConnected) returnFocus.current.focus();
  }, [active]);

  function rememberFocus() {
    returnFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  }

  function openStudy(name: StudyName) {
    rememberFocus();
    setStudy(name);
  }

  function openGuide() {
    rememberFocus();
    setGuideOpen(true);
  }
  return (
    <>
      <div hidden={!active} inert={!active || undefined}>
        <App onStudy={openStudy} onGuide={openGuide} active={active} />
      </div>
      {guideOpen && (
        <Suspense fallback={<p role="status">Ouverture du guide technique…</p>}>
          <TechnicalGuide onClose={() => setGuideOpen(false)} />
        </Suspense>
      )}
      {study && <StudyPreview key={study} name={study} onClose={() => setStudy(null)} />}
    </>
  );
}
installDecimalComma(document);
createRoot(document.getElementById('root')!).render(
  <ScreenBoundary whole>
    <Root />
  </ScreenBoundary>,
);
