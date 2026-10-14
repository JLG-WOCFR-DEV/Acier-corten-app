const fs = require('node:fs');
const cp = require('node:child_process');
const proof = 'docs/verification/implementation-u204-2026-10-11/';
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
  try {
    await wait(() => evaluate(`return !!document.querySelector('.drawing-tools') && !document.querySelector('.app.busy');`));
    const identity = await evaluate(`return {href:location.href,native:!!window.__TAURI_INTERNALS__,width:innerWidth,height:innerHeight};`);
    check('native inspector targets the Tauri app with its native bridge', identity.href === 'tauri://localhost' && identity.native);
    if (mode === 'reopen') {
      await wait(() => evaluate(`return document.documentElement.dataset.displayScale==='2';`));
      check('native close and reopen recover the HDPI preference', await evaluate(`return document.querySelector('[aria-label="Taille de l’interface (HDPI)"]').value==='2';`));
      check('reopened native project has the corrected source', read(root + '/project.json').source_cursor === 1);
      await screenshot('native-reopened.png');
      fs.writeFileSync(proof + 'native-reopen-checks.json', JSON.stringify({ passed: checks.length, checks, identity }, null, 2) + '\n');
      return;
    }
    const before = fs.readFileSync(root + '/project.json', 'utf8');
    for (const value of [1, 1.5, 2]) {
      await scale(value);
      check(`native typography at ${value * 100}% follows the preference`, await evaluate(`return Math.abs(parseFloat(getComputedStyle(document.documentElement).fontSize)-${13 * value})<0.1;`));
      check(`native scale ${value * 100}% leaves project bytes unchanged`, fs.readFileSync(root + '/project.json', 'utf8') === before);
      await screenshot(`native-${value * 100}.png`);
    }
    await key('.drawing-interaction', 'Enter');
    check('native selection selects the actual local observation', await evaluate(`return !!document.querySelector('.finding.focused');`));
    await click('Déplacer le dessin');
    await key('.drawing-interaction', 'ArrowLeft'); await key('.drawing-interaction', 'ArrowUp');
    let m = await matrix(); check('native free pan moves in both axes', m.x === -20 && m.y === -20);
    await click('Agrandir'); m = await matrix(); check('native zoom scales the panned viewport consistently', m.zoom === 1.25 && m.x === -25 && m.y === -25);
    await click('Mesurer'); await key('.drawing-interaction', 'Enter'); await key('.drawing-interaction', 'ArrowRight', true); await key('.drawing-interaction', 'Enter');
    check('native keyboard measurement remains ten millimetres after pan, zoom and HDPI', await evaluate(`return document.querySelector('.drawing-instructions').textContent.trim()==='10 mm';`));
    await screenshot('native-measurement.png');
    await key('.drawing-interaction', 'Escape');
    check('native Escape clears the temporary measurement', await evaluate(`return !document.querySelector('.drawing-instructions').textContent.trim().startsWith('10 mm');`));
    await click('Recentrer'); m = await matrix(); check('native framing resets the viewport', m.zoom === 1 && m.x === 0 && m.y === 0);
    check('native selection, pan and measurement never write the project', fs.readFileSync(root + '/project.json', 'utf8') === before);
    await click('Ajouter un pont');
    await wait(() => evaluate(`return !!document.querySelector('.correction-handle');`));
    check('native bridge tool opens Cutting and correction handles', await evaluate(`return document.querySelector('.app').dataset.journeyStep==='cutting' && !document.querySelector('.correction-tools');`));
    for (const [label, value] of [['Point X',110],['Point Y',150],['Arrivée X',10],['Arrivée Y',150],['Largeur du pont',8]]) await setField(label,value);
    const handle = '[aria-label="Départ du pont"]';
    await key(handle,'ArrowRight'); await wait(() => lines(trace).filter(r=>r.operation==='preview_correction').length===1);
    await key(handle,'ArrowLeft'); await key(handle,'ArrowDown'); await key(handle,'ArrowUp');
    await wait(() => lines(responseFile).filter(r=>r.event==='result' && r.data?.purpose==='transient_preview_not_a_revision').length===2);
    await wait(() => evaluate(`return !document.querySelector('.inspection')?.textContent.includes('DISCONNECTED_METAL');`));
    const previews = lines(trace).filter(r=>r.operation==='preview_correction');
    check('native successive keyboard positions coalesce into two real previews', previews.length===2);
    check('native latest preview uses the final physical coordinates', JSON.stringify(previews.at(-1).parameters.start) === JSON.stringify([110,150]) && JSON.stringify(previews.at(-1).parameters.end) === JSON.stringify([10,150]));
    check('native previews do not change the active project revision', fs.readFileSync(root + '/project.json','utf8')===before);
    const geometry = await evaluate(`const r=document.querySelector('.plate').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,viewport:{width:innerWidth,height:innerHeight}};`);
    await wait(() => evaluate(`return document.querySelector('.metal-preview img').complete;`));
    await screenshot('native-preview.png');
    const coordinates = [geometry.x+geometry.width*.2,geometry.y+geometry.height*(.5+2/300),geometry.x+geometry.width*.05,geometry.y+geometry.height*.6].map(Math.round);
    const pixels=JSON.parse(cp.execFileSync('.venv/bin/python',['-c',"import json,sys;from PIL import Image;im=Image.open(sys.argv[1]);a=list(map(int,sys.argv[2:]));b=im.getpixel(tuple(a[:2]));f=im.getpixel(tuple(a[2:]));print(json.dumps({'bridge':b,'frame':f,'painted':max(b[:3])-min(b[:3])>20 and all(abs(x-y)<4 for x,y in zip(b,f))}))",proof+'native-preview.png',...coordinates.map(String)],{encoding:'utf8'}));
    console.log('native pixel measurement',JSON.stringify({geometry,pixels}));
    check('native transient bridge is painted in the owned window',pixels.painted);
    await key(handle,'Escape');
    await wait(() => evaluate(`return document.querySelector('.inspection')?.textContent.includes('DISCONNECTED_METAL');`));
    check('native Escape restores the stored report without proposing a correction', !lines(trace).some(r=>r.operation==='propose_correction'));
    await key(handle,'Enter');
    await wait(() => evaluate(`return [...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Appliquer et réanalyser' && !b.disabled);`));
    check('native Enter creates one proposal without applying it', lines(trace).filter(r=>r.operation==='propose_correction').length===1 && fs.readFileSync(root+'/project.json','utf8')===before);
    await click('Appliquer et réanalyser');
    await wait(() => evaluate(`return document.querySelector('[aria-label="Annuler la correction"]')?.getAttribute('aria-disabled')!=='true';`));
    const applied = read(root+'/project.json'); check('native apply publishes a new corrected source', applied.source_cursor===1 && applied.active_revision!==JSON.parse(before).active_revision);
    await click('Annuler la correction');
    await wait(() => evaluate(`return document.querySelector('[aria-label="Rétablir la correction"]')?.getAttribute('aria-disabled')!=='true';`));
    const undone=read(root+'/project.json'); check('native toolbar undo restores the original source and analyzes it', undone.source_cursor===0 && undone.source.sha256===undone.source_versions[0].sha256 && !undone.dirty);
    await click('Rétablir la correction');
    await wait(() => evaluate(`return document.querySelector('[aria-label="Annuler la correction"]')?.getAttribute('aria-disabled')!=='true';`));
    const redone=read(root+'/project.json'); check('native toolbar redo restores the corrected source and analyzes it', redone.source_cursor===1 && redone.source.sha256===applied.source.sha256 && !redone.dirty);
    await click('Exporter'); await wait(() => evaluate(`return !!document.querySelector('[role="menu"]');`));
    check('native export menu names the two cutting formats and the dossier', await evaluate(`return document.querySelectorAll('[role="menuitem"]').length===3 && !document.querySelector('.drawing-export-reason');`));
    await key('[role="menu"]','Escape');
    await wait(() => evaluate(`return !document.querySelector('[role="menu"]');`));
    check('native export menu closes with Escape', await evaluate(`return document.activeElement?.dataset.drawingTool==='export';`));
    check('native idle footer does not display a completed operation as ongoing', await evaluate(`return !/Traitement|redo|request_id/.test(document.querySelector('.statusbar [role="status"]').textContent);`));
    const source = root+'/'+redone.source.path, missing = source+'.u204-test-missing';
    if(!source.startsWith(root+'/') || redone.source.path.includes('..')) throw Error('Only owned source may be moved');
    const analyze = async () => {
      await evaluate(`document.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}));return true;`);
      await wait(()=>evaluate(`return [...document.querySelectorAll('[role="option"]')].some(n=>n.textContent.trim()==='Analyser la géométrie');`));
      await click('Analyser la géométrie');
      await wait(()=>evaluate(`return !document.querySelector('.app.busy') && !!visibleIssue();`));
    };
    fs.renameSync(source, missing);
    try {
      await analyze();
      check('real missing source displays a human cause and action',await evaluate(`const n=visibleIssue();return /Source à vérifier/.test(n.innerText)&&!/file_missing|sha256|request_id/.test(n.innerText)&&!n.querySelector('details').open;`));
      check('failed native analysis blocks correction and export of the old snapshot',await evaluate(`return document.querySelector('[aria-label="Annuler la correction"]').getAttribute('aria-disabled')==='true' && /Action interrompue/.test(document.querySelector('.statusbar [role="status"]').textContent);`));
      await screenshot('native-error.png');
      await evaluate(`const n=visibleIssue().querySelector('summary');n.click();return true;`);
      check('native technical details retain the actual worker error',await evaluate(`const n=visibleIssue();return n.querySelector('details').open && n.innerText.includes('Source du projet modifiée : réimporter comme nouvelle variante');`));
      await screenshot('native-error-details.png');
      await evaluate(`const n=[...visibleIssue().querySelector('.issue-actions').querySelectorAll('button')].find(n=>n.textContent.trim()==='Fermer');n.click();return true;`);
      await wait(()=>evaluate(`return !visibleIssue();`));
      check('dismissing the issue keeps the project verification requirement',await evaluate(`return /Projet à vérifier/.test(document.querySelector('.statusbar [role="status"]').textContent)&&document.querySelector('[aria-label="Annuler la correction"]').getAttribute('aria-disabled')==='true';`));
      await analyze();
    } finally {fs.renameSync(missing,source);}
    const writesBefore=lines(trace).filter(r=>['apply_correction','undo','redo'].includes(r.operation)).length;
    await click('Vérifier le projet');
    await wait(()=>evaluate(`return !document.querySelector('.app.busy') && !visibleIssue() && document.querySelector('[aria-label="Annuler la correction"]').getAttribute('aria-disabled')!=='true';`));
    check('explicit verification reads the restored project without replaying a write',lines(trace).filter(r=>['apply_correction','undo','redo'].includes(r.operation)).length===writesBefore && lines(trace).at(-1).operation==='open_project');
    await click('Dossier atelier');
    await wait(()=>evaluate(`return !!document.querySelector('[data-dossier]');`));
    check('native dossier names its review scope',await evaluate(`return document.querySelector('[data-dossier]').innerText.includes('Dossier prêt pour revue');`));
    await setField('Quantité par panneau','');
    await wait(()=>evaluate(`return /Quantité à corriger/.test(document.querySelector('.statusbar [role="status"]').textContent);`));
    check('native invalid quantity replaces the ready dossier status',await evaluate(`return /Quantité à corriger/.test(document.querySelector('.statusbar [role="status"]').textContent) && !document.querySelector('[data-dossier]').innerText.includes('Dossier prêt pour revue');`));
    await setField('Quantité par panneau','1');
    await wait(()=>evaluate(`return /Dossier prêt pour revue/.test(document.querySelector('.statusbar [role="status"]').textContent);`));
    await screenshot('native-final.png');
    const requests=lines(trace);
    check('native toolbar sends each explicit mutation once', ['apply_correction','undo','redo'].every(op=>requests.filter(r=>r.operation===op).length===1));
    check('native toolbar sends neither calculation nor implicit exports', !requests.some(r=>r.operation==='calculate'||r.operation.startsWith('export')));
    check('native worker payloads contain no UI or Tauri correlation metadata',requests.every(r=>!('request_id' in r)&&!('protocol_version' in r)&&!('zoom' in r)&&!('displayScale' in r)));
    fs.writeFileSync(proof+'requests.json',JSON.stringify(requests,null,2)+'\n');
    fs.writeFileSync(proof+'native-checks.json',JSON.stringify({passed:checks.length,checks,native:true,identity,pixels,geometry,solvers_run:false,scope:'actual Tauri/WebKit app driven through owned remote inspector with DOM click/keyboard events; actual Python worker and isolated project/app data; no OS pointer or file-dialog walkthrough'},null,2)+'\n');
  } finally { ws.close(); }
})().catch(error=>{console.error(error);process.exit(1)});
