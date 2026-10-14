const {chromium}=require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs=require('node:fs');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{
 const results=[];
 for(const [fixture,module,exercise,ready] of [
  ['correctionPreview','correctionPreview','exerciseCorrectionPreviews','[aria-label="Départ du pont"]'],
  ['correctionKeyboard','correctionKeyboard','exerciseCorrectionKeyboard','[aria-label="Départ du pont"]'],
  ['workbenchEffect','workbenchEffect','exerciseWorkbenchEffect','[aria-label="Épaisseur de la copie"]']
 ]){const p=await b.newPage();const errors=[];p.on('pageerror',e=>errors.push(String(e)));await p.goto(`http://127.0.0.1:5173/tests/${fixture}.fixture.html`);await p.locator(ready).waitFor();const result=await p.evaluate(async({module,exercise})=>(await import(`/tests/${module}.browser.mjs`))[exercise](),{module,exercise});if(fixture==='correctionPreview'){
 const before=await p.evaluate(async()=>{const f=(await import('/tests/correctionPreview.fixture.tsx')).fixtureControl;return {requests:f.requests.length,commits:f.commits.length,previews:f.previews.filter(Boolean).length};});
 const box=await p.locator('[aria-label="Poignées de correction"]').boundingBox();
 await p.mouse.move(box.x+box.width*.55,box.y+box.height*.5);await p.mouse.down();await p.mouse.move(box.x+box.width*.25,box.y+box.height*.5);
 await p.waitForFunction(async count=>(await import('/tests/correctionPreview.fixture.tsx')).fixtureControl.requests.length===count+1,before.requests);
 await p.mouse.move(box.x-15,box.y+box.height*.5);await p.mouse.up();
 await p.evaluate(async()=>{const f=(await import('/tests/correctionPreview.fixture.tsx')).fixtureControl;f.requests.at(-1).resolve();});
 await p.waitForTimeout(30);
 const valid=await p.evaluate(async before=>{const f=(await import('/tests/correctionPreview.fixture.tsx')).fixtureControl;return f.commits.length===before.commits&&f.previews.filter(Boolean).length===before.previews;},before);
 if(!valid)throw Error('Outside pointer release accepted a correction or late preview');
 result.checks.push('real pointer release outside cancels the gesture without a commit or late preview');result.passed++;
 }result.page_errors=errors;if(errors.length)throw Error(errors.join('\n'));results.push({fixture,...result});await p.close();}
 const result={passed:results.reduce((total,item)=>total+item.passed,0),results};fs.writeFileSync('docs/verification/implementation-u204-2026-10-11/correction-regression-checks.json',JSON.stringify(result,null,2));console.log(result);
 }finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
