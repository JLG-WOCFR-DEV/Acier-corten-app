import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const mode=process.argv[2];
if(!['--check','--write'].includes(mode))throw Error('Use --check or --write');
const files=[
 'src/main.tsx','src/RecipePanel.tsx','src/CuttingPromptWorkflow.tsx',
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
