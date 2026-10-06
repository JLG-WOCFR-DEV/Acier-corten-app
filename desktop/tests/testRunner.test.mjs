import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync, mkdirSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';

// Exercise the real npm command with an isolated failing corpus. A failure in
// an early file must not hide later results or execute browser-only recipes.
test('npm test discovers Node files, reports later results and fails the complete run',()=>{
 const script=JSON.parse(readFileSync(new URL('../package.json',import.meta.url),'utf8')).scripts.test;
 const root=mkdtempSync(join(tmpdir(),'acier-node-discovery-'));
 try{
  mkdirSync(join(root,'tests'));
  writeFileSync(join(root,'package.json'),JSON.stringify({private:true,scripts:{test:script}}));
  writeFileSync(join(root,'tests/01-fail.test.mjs'),"import {test} from 'node:test'; import assert from 'node:assert/strict'; test('EARLY_FAILURE',()=>assert.fail('intentional failure'));\n");
  writeFileSync(join(root,'tests/02-pass.test.mjs'),"import {test} from 'node:test'; test('LATER_RESULT',()=>{});\n");
  writeFileSync(join(root,'tests/03-ignored.browser.mjs'),"throw Error('BROWSER_RECIPE_EXECUTED');\n");
  // A nested Node test process otherwise inherits the parent's child-runner mode.
  const env={...process.env}; delete env.NODE_TEST_CONTEXT;
  const run=spawnSync(process.platform==='win32'?'npm.cmd':'npm',['test'],{cwd:root,encoding:'utf8',timeout:20000,env});
  assert.ifError(run.error);
  assert.notEqual(run.status,0);
  const output=run.stdout+run.stderr;
  assert.match(output,/EARLY_FAILURE/);
  assert.match(output,/LATER_RESULT/);
  assert.doesNotMatch(output,/BROWSER_RECIPE_EXECUTED/);
 }finally{rmSync(root,{recursive:true,force:true});}
});
