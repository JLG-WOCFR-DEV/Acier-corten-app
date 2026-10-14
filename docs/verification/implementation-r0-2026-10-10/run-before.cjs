const {chromium}=require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try{
 const p=await b.newPage({viewport:{width:1440,height:940}});let i=0;
 await p.route('**/preview-project.json',async route=>{const data=JSON.parse(fs.readFileSync('desktop/public/preview-project.json'));data.path=i++===0?'A':'B';data.runs=[];data.panels[0].findings=[{code:'DISCONNECTED_METAL',severity:'warning',message:'Synthétique',position_mm:[20,30]}];await route.fulfill({json:data});});
 await p.goto('http://127.0.0.1:5173/tests/.r0OriginalFixture.html');
 const demo=async()=>{await p.getByText('Démonstrations et exemples techniques',{exact:true}).click();await p.getByRole('button',{name:'Voir un projet de démonstration',exact:true}).click();await p.locator('.workspace').waitFor();};
 await demo();await p.getByRole('button',{name:'Dessin 2D',exact:true}).click();await p.locator('button.finding').first().click();
 await p.getByRole('button',{name:'Bibliothèque',exact:true}).click();await demo();
 const result={source_commit:'61b8fd2',native:false,old_marker_survives_project_change:await p.locator('.plate > svg.overlay circle').count()===1,resize:{}};
 for(const end of ['pointercancel','blur']){
 const separator=p.locator('[role="separator"]').first();
 await separator.evaluate(node=>node.dispatchEvent(new PointerEvent('pointerdown',{pointerId:11,clientX:270,bubbles:true})));
 await p.evaluate(()=>window.dispatchEvent(new PointerEvent('pointermove',{pointerId:11,clientX:310})));await p.waitForTimeout(60);
 const width=()=>p.locator('.parameters').evaluate(node=>node.getBoundingClientRect().width);const before=await width();
 if(end==='blur')await p.evaluate(()=>window.dispatchEvent(new Event('blur')));else await p.evaluate(()=>window.dispatchEvent(new PointerEvent('pointercancel',{pointerId:11})));
 await p.evaluate(()=>window.dispatchEvent(new PointerEvent('pointermove',{pointerId:11,clientX:370})));await p.waitForTimeout(60);
 result.resize[end]={before,after:await width(),still_changes:(await width())!==before};
 await p.evaluate(()=>window.dispatchEvent(new PointerEvent('pointerup',{pointerId:11})));
 }
 fs.writeFileSync('docs/verification/implementation-r0-2026-10-10/interaction-before.json',JSON.stringify(result,null,2));console.log(result);
 }finally {await b.close();for(const file of ['desktop/src/.r0OriginalApp.tsx','desktop/tests/.r0OriginalFixture.tsx','desktop/tests/.r0OriginalFixture.html'])fs.rmSync(file,{force:true});}
})().catch(e=>{console.error(e);process.exit(1)});
