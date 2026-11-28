import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import App from '../src/App';

function Fixture() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button id="toggle-workbench" onClick={() => setOpen((value) => !value)}>
        Basculer l’atelier de recette
      </button>
      {open && <App active={true} onStudy={() => {}} onGuide={() => {}} />}
    </>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
