import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import StudyPreview from './StudyPreview';

function Root() {
  const [study, setStudy] = useState(false),
    studyReturn = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!study && studyReturn.current?.isConnected) studyReturn.current.focus();
  }, [study]);
  function openStudy() {
    studyReturn.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setStudy(true);
  }
  return (
    <>
      <div hidden={study} inert={study || undefined}>
        <App onRamuresStudy={openStudy} active={!study} />
      </div>
      {study && <StudyPreview onClose={() => setStudy(false)} />}
    </>
  );
}
createRoot(document.getElementById('root')!).render(<Root />);
