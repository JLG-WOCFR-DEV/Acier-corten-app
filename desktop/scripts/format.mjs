import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const mode=process.argv[2];
if(!['--check','--write'].includes(mode))throw Error('Use --check or --write');
const files=[
 'src/main.tsx','src/DebugPanel.tsx','src/App.tsx','src/views/GeometryView.tsx','src/views/MechanicsView.tsx',
 'src/views/ResultsView.tsx','src/views/WorkbenchPreview.tsx','src/views/LibraryView.tsx',
 'src/views/VariantsView.tsx','src/workbench/Field.tsx','src/workbench/display.ts','src/workbench/types.ts','src/RecipePanel.tsx','src/CuttingPromptWorkflow.tsx',
 'src/WorkshopBending.tsx','src/BendingStudyForm.tsx','src/BendingStudyTransfer.tsx',
 'src/MaterialCurveForm.tsx','src/SectionBendingBench.tsx','src/SectionCouponPreview.tsx',
 'src/SectionUnloadComparison.tsx','src/workshopBending.css','src/cuttingPrompt.css',
 'src/actionIcon.css','src/workbench.css','src/style.css',
];
const cwd=fileURLToPath(new URL('../',import.meta.url));
const cli=fileURLToPath(new URL('../node_modules/prettier/bin/prettier.cjs',import.meta.url));
const result=spawnSync(process.execPath,[cli,mode,...files],{cwd,stdio:'inherit'});
if(result.error)throw result.error;
process.exitCode=result.status??1;
