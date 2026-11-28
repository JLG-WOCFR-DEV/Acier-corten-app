import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from '../src/App';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseJourney } from './journey.browser.mjs';
import '../src/probe/shadcn.css';
export const fixtureControl = { errors: captureBrowserErrors() };
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <button
      onClick={async () => {
        document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exerciseJourney());
      }}
    >
      Run journey checks
    </button>
    <output id="recipe-result" />
    <App active={true} onStudy={() => {}} onGuide={() => {}} />
  </StrictMode>,
);
