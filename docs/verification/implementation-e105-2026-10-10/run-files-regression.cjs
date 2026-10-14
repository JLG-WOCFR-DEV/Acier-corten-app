const {chromium}=require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs=require('node:fs');
(async()=>{const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{const results=[];
for(const [module,exercise] of [['materialCurve','exerciseMaterialCurveImports'],['bendingStudyTransfer','exerciseStudyTransfers'],['sectionBending','exerciseSectionBendingBench'],['sectionBending','exerciseSectionShapeExtremes']]){
 const page=await browser.newPage({viewport:{width:1440,height:940}});const errors=[];page.on('pageerror',error=>errors.push(String(error)));await page.goto('http://127.0.0.1:5173/tests/workshopBending.fixture.html');await page.getByRole('button',{name:'Ouvrir le panneau ajouré',exact:true}).waitFor();
 const result=await page.evaluate(async({module,exercise})=>(await import(`/tests/${module}.browser.mjs`))[exercise](),{module,exercise});results.push({exercise,...result,page_errors:errors});if(errors.length)throw Error(errors.join('\n'));await page.close();
}
fs.writeFileSync('docs/verification/implementation-e105-2026-10-10/files-browser-checks.json',JSON.stringify(results,null,2));console.log(results);
}finally{await browser.close();}})().catch(error=>{console.error(error);process.exit(1)});
