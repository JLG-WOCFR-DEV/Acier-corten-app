import { readFileSync } from 'node:fs';
export const snapshot = () => JSON.parse(readFileSync(new URL('./pairedViews.fixture.json', import.meta.url))).snapshot;
export const points = { x: 10, y: 20, x2: 30, y2: 40, width: 8, radius: 5, amount: 1 };
export function modelInput(overrides = {}) {
  const data = snapshot();
  return {
    data,
    config: structuredClone(data.project),
    unsaved: false,
    native: true,
    busy: false,
    error: '',
    motifsOpen: false,
    unconfirmedProject: false,
    quantityDraft: null,
    mode: 'geometry',
    panel: 1,
    runChoice: '',
    solver: 'calculix',
    study: false,
    correction: 'bridge',
    points,
    contourTolerance: 0.2,
    protectedZones: [],
    proposal: null,
    showProposal: false,
    livePreview: null,
    findingSelection: null,
    ...overrides,
  };
}
