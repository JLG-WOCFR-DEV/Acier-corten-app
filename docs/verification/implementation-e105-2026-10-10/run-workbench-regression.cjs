const {chromium}=require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try {
 const page=await browser.newPage({viewport:{width:1440,height:940}});
 const results={}; const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto('http://127.0.0.1:5173/tests/correctionKeyboard.fixture.html');
 await page.locator('[aria-label="Départ du pont"]').waitFor();
 results.keyboard=await page.evaluate(async()=> (await import('/tests/correctionKeyboard.browser.mjs')).exerciseCorrectionKeyboard());
 await page.goto('http://127.0.0.1:5173/');
 results.views=await page.evaluate(async()=> (await import('/tests/workbenchViews.browser.mjs')).exerciseWorkbenchViews());
 let iteration=0;
 await page.route('**/preview-project.json',async route=>{
   const data=JSON.parse(fs.readFileSync('desktop/public/preview-project.json','utf8'));data.path=iteration++===0?'A':'B';data.runs=[];data.project.settings.panels=2;for(const r of data.project.revisions)r.settings.panels=2;
   data.panels[0].findings=[{code:'DISCONNECTED_METAL',severity:'warning',message:'Observation synthétique',position_mm:[20,30]}];
   data.panels.push({...data.panels[0],index:2,findings:[{...data.panels[0].findings[0],position_mm:[70,60]}]});
   await route.fulfill({json:data});
 });
 await page.goto('http://127.0.0.1:5173/tests/workbenchR0.fixture.html');
 await page.getByText('Démonstrations et exemples techniques',{exact:true}).click(); await page.getByRole('button',{name:'Voir un projet de démonstration',exact:true}).click();
 await page.getByRole('button',{name:'Dessin 2D',exact:true}).click();
 await page.locator('button.finding').first().click();
 const marker=page.locator('.plate > svg.overlay circle');
 const checks=[];const check=(name,ok)=>{if(!ok)throw Error(name);checks.push(name);};
 check('actual finding marker uses SVG coordinates',await marker.getAttribute('cx')==='20'&&await marker.getAttribute('cy')==='30');
 // Panel switching removes selection permanently, including on returning.
 await page.getByRole('button',{name:'Panneau 02',exact:true}).click();check('panel B clears marker',await marker.count()===0);
 await page.getByRole('button',{name:'Panneau 01',exact:true}).click();check('returning panel A does not resurrect marker',await marker.count()===0);
 await page.locator('button.finding').first().click();
 await page.getByRole('button',{name:'Bibliothèque',exact:true}).click();
 await page.getByText('Démonstrations et exemples techniques',{exact:true}).click(); await page.getByRole('button',{name:'Voir un projet de démonstration',exact:true}).click(); await page.locator('.workspace').waitFor();
 check('new project clears marker',await marker.count()===0);
 const resize=page.locator('[role="separator"]').first();
 const width=()=>page.locator('.parameters').evaluate(e=>e.getBoundingClientRect().width);
 const pointer=async(type,id,x)=>resize.evaluate((node,{type,id,x})=>node.dispatchEvent(new PointerEvent(type,{pointerId:id,clientX:x,bubbles:true})),{type,id,x});
 const move=async(id,x)=>page.evaluate(({id,x})=>window.dispatchEvent(new PointerEvent('pointermove',{pointerId:id,clientX:x})),{id,x});
 const pause=()=>page.waitForTimeout(80);
 for(const end of ['pointercancel','blur','unmount']){
   await pointer('pointerdown',11,270);await move(11,310);await pause();const before=await width();
   if(end==='unmount')await page.locator('#toggle-workbench').click();
   else if(end==='blur')await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
   else await page.evaluate(()=>window.dispatchEvent(new PointerEvent('pointercancel',{pointerId:11})));
   await move(11,370);await pause();
   if(end==='unmount'){await page.locator('#toggle-workbench').click();await page.getByText('Démonstrations et exemples techniques',{exact:true}).click(); await page.getByRole('button',{name:'Voir un projet de démonstration',exact:true}).click();}
   check('resize stops after '+end,Math.abs(await width()-before)<1);
 }
 await page.getByRole('button',{name:'Dessin 2D',exact:true}).click();
 check('drawing identifies Y down',await page.locator('.axis').textContent().then(v=>v.includes('Y ↓')&&v.includes('Repère du dessin')));
 results.interactions={passed:checks.length,checks,native:false,scope:'actual App with synthetic snapshots; panel/project selection and interrupted resizing'};
 results.page_errors=errors;
 fs.writeFileSync('docs/verification/implementation-e105-2026-10-10/workbench-checks.json',JSON.stringify(results,null,2));
 console.log(JSON.stringify(results)); await page.screenshot({path:'docs/verification/implementation-e105-2026-10-10/workbench.png'});
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
