const fs = require('node:fs');
const cp = require('node:child_process');
const proof = 'docs/verification/implementation-u205-2026-10-11/';
const [url, root, trace, responseFile, pid, mode = 'exercise'] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(file));
const lines = file => fs.existsSync(file) ? fs.readFileSync(file, 'utf8').trim().split('\n').filter(Boolean).map(JSON.parse) : [];
(async () => {
  const ws = new WebSocket(url);
  let target, sequence = 0, outer = 0;
  const pending = new Map();
  const ready = new Promise(resolve => {
    ws.onmessage = ({ data }) => {
      const frame = JSON.parse(data);
      if (frame.method === 'Target.targetCreated' && frame.params.targetInfo.type === 'page') { target = frame.params.targetInfo.targetId; resolve(); }
      if (frame.method === 'Target.dispatchMessageFromTarget') {
        const message = JSON.parse(frame.params.message), deferred = pending.get(message.id);
        if (deferred) { pending.delete(message.id); if (message.error || message.result.wasThrown) deferred.reject(Error(JSON.stringify(message))); else deferred.resolve(message.result.result.value); }
      }
    };
  });
  await ready;
  async function evaluate(body) {
    const id = ++sequence;
    const result = new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
    ws.send(JSON.stringify({ id: ++outer, method: 'Target.sendMessageToTarget', params: { targetId: target, message: JSON.stringify({ id, method: 'Runtime.evaluate', params: { expression: `JSON.stringify((()=>{const visibleIssue=()=>[...document.querySelectorAll('.issue-notice[role="alert"]')].find(n=>n.getClientRects().length && getComputedStyle(n).visibility!=='hidden');${body}})())`, returnByValue: true } }) } }));
    return JSON.parse(await result);
  }
  const wait = async read => { for (const end = Date.now() + 15000; Date.now() < end;) { const value = await read(); if (value) return value; await new Promise(resolve => setTimeout(resolve, 50)); } throw Error('Native UI condition timed out'); };
  const checks = [];
  const check = (name, value) => { if (!value) throw Error(name); checks.push(name); console.log(name); };
  const click = async name => evaluate(`const b=[...document.querySelectorAll('button')].find(n=>n.getAttribute('aria-label')===${JSON.stringify(name)}||n.textContent.trim()===${JSON.stringify(name)});if(!b)throw Error('Missing owned button');b.click();return true;`);
  const key = async (selector, key, shift = false) => evaluate(`const n=document.querySelector(${JSON.stringify(selector)});if(!n)throw Error('Missing key target');n.focus();n.dispatchEvent(new KeyboardEvent('keydown',{key:${JSON.stringify(key)},shiftKey:${shift},bubbles:true}));return true;`);
  const setField = async (label, value) => evaluate(`const label=[...document.querySelectorAll('label.field')].find(n=>n.querySelector('span')?.textContent===${JSON.stringify(label)});if(!label)throw Error('Missing field');const n=label.querySelector('input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(n,${JSON.stringify(String(value))});n.dispatchEvent(new Event('input',{bubbles:true}));return true;`);
  const scale = async value => { await evaluate(`const n=document.querySelector('[aria-label="Taille de l’interface (HDPI)"]');n.value=${JSON.stringify(String(value))};n.dispatchEvent(new Event('change',{bubbles:true}));return true;`); await wait(() => evaluate(`return document.documentElement.dataset.displayScale===${JSON.stringify(String(value))};`)); };
  const matrix = () => evaluate(`const m=new DOMMatrix(getComputedStyle(document.querySelector('.metal-preview')).transform);return {zoom:m.a,x:m.e,y:m.f};`);
  const screenshot = async name => {
    await new Promise(resolve=>setTimeout(resolve,250));
    const window = cp.execFileSync('xdotool', ['search', '--onlyvisible', '--pid', pid], { encoding: 'utf8' }).trim().split('\n')[0];
    if (cp.execFileSync('xdotool', ['getwindowpid', window], { encoding: 'utf8' }).trim() !== pid) throw Error('Only the owned native window may be captured');
    cp.execFileSync('import', ['-window', window, proof + name]);
  };
  const setInput=async(selector,value)=>evaluate(`const n=document.querySelector(${JSON.stringify(selector)});Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(n,${JSON.stringify(value)});n.dispatchEvent(new Event('input',{bubbles:true}));return true;`);
  const setSvg=async(value)=>evaluate(`const n=document.querySelector('[aria-label="Code SVG reçu"]');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(n,${JSON.stringify(value)});n.dispatchEvent(new Event('input',{bubbles:true}));return true;`);
  const getProject=()=>lines(responseFile).filter(r=>r.event==='result' && r.data?.project).at(-1).data;
  try {
    await wait(()=>evaluate(`return !!document.querySelector('.workspace') && !document.querySelector('.app.busy');`));
    const identity=await evaluate(`return {href:location.href,native:!!window.__TAURI_INTERNALS__,width:innerWidth,height:innerHeight};`);
    check('native proof targets the owned Tauri app and bridge',identity.href==='tauri://localhost'&&identity.native);
    const original=fs.readFileSync(root+'/project.json','utf8');
    await click('Bibliothèque');await wait(()=>evaluate(`return document.querySelectorAll('.motif-card').length===12 && !document.querySelector('.app.busy') && !document.querySelector('.library-entrypoints [data-action="import"]').disabled;`));
    if(mode==='reopen'){
      check('HDPI 200 percent survives native restart',await evaluate(`return document.documentElement.dataset.displayScale==='2';`));
      await evaluate(`document.querySelector('.library-entrypoints [aria-label="Décrire une idée"]').click();return true;`);await wait(()=>evaluate(`return document.querySelector('.cutting-dialog[open]')?.dataset.promptStep==='3';`));
      check('saved manual SVG survives restart with its full content',await evaluate(`return document.querySelector('[aria-label="Code SVG reçu"]').value===${JSON.stringify(fs.readFileSync('examples/laser-tree-brief.svg','utf8'))};`));
      check('restart never restores a previous check as current',await evaluate(`return !document.querySelector('.cutting-verdict');`));
      await screenshot('native-reopened.png');
      fs.writeFileSync(proof+'native-reopen-checks.json',JSON.stringify({passed:checks.length,checks,identity},null,2)+'\n');return;
    }
    check('native library offers existing import and manual idea separately',await evaluate(`return document.querySelectorAll('.library-entrypoints button').length===3 && !document.querySelector('.library-entrypoints [data-action="import"]').disabled && document.querySelector('.library-entrypoints').innerText.includes('Copier-coller avec ChatGPT');`));
    await evaluate(`document.querySelector('.library-material summary').click();return true;`);
    check('native material disclosure keeps its summary before its fields',await evaluate(`return document.querySelector('.library-material summary').getBoundingClientRect().top<document.querySelector('.library-material input').getBoundingClientRect().top;`));
    await setInput('[aria-label="Épaisseur dans la bibliothèque"]','5');await setInput('.library-search input','Ramures');
    await wait(()=>evaluate(`return document.querySelectorAll('.motif-card').length===1;`));
    check('native search and material changes do not mutate the original project',fs.readFileSync(root+'/project.json','utf8')===original);
    await screenshot('native-library.png');
    await click('Utiliser ce motif');await wait(()=>evaluate(`return !!document.querySelector('.workspace') && !document.querySelector('.app.busy');`));
    const motif=getProject();
    check('native use creates a distinct local motif copy with the chosen thickness',motif.path!==root && motif.project.settings.thickness_mm===5 && lines(trace).filter(r=>r.operation==='create_motif_draft').length===1);
    await click('Bibliothèque');await wait(()=>evaluate(`return !!document.querySelector('.library-search input') && !document.querySelector('.app.busy') && !document.querySelector('.library-entrypoints [aria-label="Décrire une idée"]').disabled;`));
    check('native library return preserves query and thickness',await evaluate(`return document.querySelector('.library-search input').value==='Ramures' && document.querySelector('[aria-label="Épaisseur dans la bibliothèque"]').value==='5';`));
    await scale(2);
    await evaluate(`document.querySelector('.library-entrypoints [aria-label="Décrire une idée"]').click();return true;`);await wait(()=>evaluate(`return document.querySelector('.cutting-dialog[open]')?.open;`));
    console.log('native opened step',await evaluate(`return {step:document.querySelector('.cutting-dialog').dataset.promptStep,notice:document.querySelector('.cutting-dialog [role="status"]').textContent,busy:!!document.querySelector('.app.busy')};`));
    check('native idea starts without a connected generator claim',await evaluate(`return document.querySelector('.cutting-dialog[open]').innerText.includes('aucun générateur connecté') && !document.querySelector('[aria-label="Prompt pour ChatGPT"]');`));
    await click('Préparer le prompt');await wait(()=>evaluate(`return document.querySelector('.cutting-dialog').dataset.promptStep==='2';`));
    check('native prompt includes the actual selected project dimensions and thickness',await evaluate(`return document.querySelector('[aria-label="Prompt pour ChatGPT"]').value.includes('Épaisseur : 5 mm') && !document.querySelector('.cutting-prompt-code').open;`));
    await evaluate(`document.querySelector('.cutting-draft-actions summary').click();return true;`);await click('Essayer l’arbre de démonstration');
    await wait(()=>evaluate(`return document.querySelector('.cutting-dialog').dataset.promptStep==='3';`));
    await click('Enregistrer le brouillon');
    await click('Vérifier le SVG');await wait(()=>evaluate(`return document.querySelector('.cutting-steps button').disabled;`));
    check('native pending SVG check locks modal closure',await evaluate(`return document.querySelector('.cutting-steps button').disabled;`));
    await wait(()=>evaluate(`return !!document.querySelector('.cutting-verdict') && !document.querySelector('.app.busy');`));
    const checked=lines(responseFile).filter(r=>r.event==='result'&&r.data?.source_sha256&&r.data?.preview_svg).at(-1).data;
    check('native explicit SVG check uses the real Python parser and one connected metal piece',checked.geometry_status==='checked_in_supported_scope' && checked.metrics.metal_components===1 && lines(trace).filter(r=>r.operation==='check_generated_svg').length===1);
    await screenshot('native-svg-check.png');
    await setSvg('<svg>invalid</svg>');await wait(()=>evaluate(`return !document.querySelector('.cutting-verdict');`));
    check('native editing invalidates a checked creation action',await evaluate(`return ![...document.querySelector('.cutting-dialog[open]').querySelectorAll('button')].some(n=>n.textContent.trim()==='Créer le projet');`));
    await click('Vérifier le SVG');await wait(()=>evaluate(`return !!document.querySelector('.cutting-dialog[open] .issue-notice') && !document.querySelector('.app.busy');`));
    check('native refusal gives a human action with technical detail collapsed',await evaluate(`const n=document.querySelector('.cutting-dialog[open] .issue-notice');return !n.querySelector('details').open && !/worker_error|request_id|source_sha256/.test(n.innerText);`));
    check('native modal has one actionable refusal without a duplicate background alert',await evaluate(`return document.querySelectorAll('.issue-notice[role="alert"]').length===1 && !!document.querySelector('.cutting-dialog[open] .issue-notice');`));
    await screenshot('native-svg-refusal.png');
    await setSvg(fs.readFileSync('examples/laser-tree-brief.svg','utf8'));await click('Vérifier le SVG');await wait(()=>evaluate(`return !!document.querySelector('.cutting-verdict') && !document.querySelector('.app.busy');`));
    await click('Créer le projet');await wait(()=>evaluate(`return !document.querySelector('.cutting-dialog[open]') && document.querySelector('.workspace') && !document.querySelector('.app.busy');`));
    const generated=getProject();
    check('native generated project is a separate real local copy with the checked source',generated.path!==root && generated.path!==motif.path && generated.project.source.sha256===checked.source_sha256 && !!generated.project.active_revision && !generated.project.dirty);
    check('native creation keeps the original project intact',fs.readFileSync(root+'/project.json','utf8')===original);
    check('native generated copy is written only in owned temporary application data',generated.path.startsWith(root.slice(0,root.lastIndexOf('/'))+'/app-data/') && fs.existsSync(generated.path+'/project.json'));
    check('native SVG creation sends one explicit write after its checks',lines(trace).filter(r=>r.operation==='create_generated_svg_draft').length===1 && lines(trace).filter(r=>r.operation==='check_generated_svg').length===3);
    check('native library and SVG path never launch a solver provider or export',!lines(trace).some(r=>r.operation==='calculate'||r.operation.startsWith('export')||r.operation.startsWith('generate_image')));
    await screenshot('native-created.png');
    fs.writeFileSync(proof+'requests.json',JSON.stringify(lines(trace),null,2)+'\n');
    fs.writeFileSync(proof+'native-checks.json',JSON.stringify({passed:checks.length,checks,identity,native:true,solvers_run:false,scope:'owned Tauri/WebKit inspector with synthetic DOM events; real Effect/Python/parser/native filesystem; temporary project and app data; no clipboard modification or file dialogs'},null,2)+'\n');
  } finally {ws.close();}
})().catch(e=>{console.error(e);process.exit(1)});
