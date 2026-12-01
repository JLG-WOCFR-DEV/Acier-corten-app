import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const mode=process.argv[2];
if(!['--check','--write'].includes(mode))throw Error('Use --check or --write');
// Oxfmt (Prettier-compatible). Every source file, so a new module cannot escape formatting; vendored CSS keeps its upstream layout.
// Tests stay listed: legacy fixtures are formatted as they are reviewed.
const files=['src/**/*.{ts,tsx,css}','!src/probe/vendor/**',
 'tests/reviewStates.test.mjs','tests/reviewStates.fixture.tsx','tests/frozenPieces.test.mjs','tests/frozenPlans.fixture.tsx',
 'tests/cuttingPlan.test.mjs','tests/workshopPackage.test.mjs','tests/workshopExports.test.mjs','tests/workshopDelivery.test.mjs',
 'tests/workshopDelivery.fixture.tsx','tests/viewSheet.test.mjs','tests/flatnessDisplay.test.mjs','tests/platesPreview.test.mjs',
 'tests/importFraming.fixture.tsx','tests/pairedViews.fixture.tsx','tests/pairedViews.browser.mjs','tests/projectsFolder.test.mjs',
 'tests/desktopService.test.mjs','tests/rasterCleanup.fixture.tsx','tests/importPreview.fixture.tsx','tests/importCandidate.fixture.tsx',
 'tests/importInspector.fixture.tsx','tests/reviewContext.test.mjs','tests/projectRecovery.test.mjs','tests/cuttingReviewSelection.test.mjs',
 'tests/cuttingReview.fixture.tsx','tests/dossierBending.fixture.tsx','tests/bendingDossier.test.mjs','tests/dossierQuantities.fixture.tsx',
 'tests/dossierInputs.test.mjs','tests/dossierReview.fixture.tsx','tests/dossierReview.test.mjs','tests/reviewPeople.fixture.tsx',
 'tests/reviewPeople.test.mjs','tests/journalTransport.test.mjs','tests/projectSession.test.mjs',
];
const cwd=fileURLToPath(new URL('../',import.meta.url));
const cli=fileURLToPath(new URL('../node_modules/oxfmt/bin/oxfmt',import.meta.url));
const result=spawnSync(process.execPath,[cli,mode,...files],{cwd,stdio:'inherit'});
if(result.error)throw result.error;
process.exitCode=result.status??1;
