// Les mêmes cycles dans l’application réelle (WebKitGTK, écran invisible, réseau coupé), sur deux projets.
// Usage : node c8-cycles-natif.mjs <binaire> <étiquette> <dossier de travail> <a.svg> <b.svg> [cycles]   (PY = interpréteur)
import { execFileSync } from 'node:child_process';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { launch } from './c7-banc-natif.mjs';
import { sonde } from './c8-sonde.mjs';

const [binary, label, folder, first, second, cycles = 30, port = 9371] = process.argv.slice(2);
const home = `${folder}/home-${label}`;
// RENDU=carte : ne force pas le rendu logiciel. WebKit masque le rendu réellement utilisé.
const extra = process.env.RENDU === 'carte' ? { LIBGL_ALWAYS_SOFTWARE: '0' } : {};
const a = await launch(binary, { home, python: process.env.PY, port: +port, extra });
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
/** Mémoire propre du processus d’affichage (PSS) et de tous les descendants de l’application, en Mo. */
function memory() {
  const parents = new Map();
  for (const pid of readdirSync('/proc').filter((name) => /^\d+$/.test(name))) {
    try {
      parents.set(+pid, +readFileSync(`/proc/${pid}/stat`, 'utf8').split(') ').at(-1).split(' ')[1]);
    } catch {
      // Le processus vient de finir.
    }
  }
  const out = { page: 0, application: 0, processus: 0 };
  for (const pid of parents.keys()) {
    let up = pid;
    while (up && up !== a.app.pid) up = parents.get(up);
    if (!up) continue;
    try {
      const mb = +readFileSync(`/proc/${pid}/smaps_rollup`, 'utf8').match(/^Pss:\s+(\d+)/m)[1] / 1024;
      out.application += mb;
      out.processus++;
      if (readFileSync(`/proc/${pid}/comm`, 'utf8').startsWith('WebKitWeb')) out.page += mb;
    } catch {
      // Idem.
    }
  }
  return { page: Math.round(out.page), application: Math.round(out.application), processus: out.processus };
}
const click = (text) =>
  a.run(
    `const b=[...document.querySelectorAll('button')].find(b=>(b.textContent.trim()===${JSON.stringify(text)}||b.getAttribute('aria-label')===${JSON.stringify(text)})&&!b.disabled);if(!b)throw Error('bouton absent : '+${JSON.stringify(text)});b.click()`,
  );
const choose = (name, value) =>
  a.run(
    `const s=document.querySelector('select[aria-label=${JSON.stringify(name)}]');Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,${JSON.stringify(value)});s.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>requestAnimationFrame(()=>setTimeout(r)))`,
  );
// ETAPES : 3d, matiere, jardin (toutes par défaut), pour isoler une croissance.
const steps = (process.env.ETAPES ?? '3d,matiere,jardin').split(',');
// CHANGEMENTS : au dernier cycle, nombre de changements de matière de plus sans fermer la vue.
const changes = +(process.env.CHANGEMENTS ?? 0);
const out = { etapes: steps, cycles: [], meme_vue: [] };
try {
  await a.until(`document.querySelectorAll('.motif-card').length===23`);
  await a.evaluate(`(${sonde.toString()})();1`);
  const create = `import sys; from oxypanel import projects
projects.new_project(sys.argv[1], sys.argv[2], {"panel_width_mm": 900.0, "panel_height_mm": 1800.0, "thickness_mm": 3.0}); projects.analyze_project(sys.argv[1])`;
  for (const [name, source] of [
    ['a', first],
    ['b', second],
  ])
    execFileSync(process.env.PY, ['-c', create, `${home}/Documents/Acier Corten/cycle-${name}`, source]);
  await a.until(
    `[...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Actualiser les projets'&&!b.disabled)`,
  );
  await click('Actualiser les projets');
  await a.until(`document.querySelectorAll('[aria-label^="Reprendre "]:not([disabled])').length===2`);
  const names = await a.run(
    `return [...document.querySelectorAll('[aria-label^="Reprendre "]')].map(b=>b.getAttribute('aria-label').slice(10))`,
  );
  const sample = async () => {
    await sleep(500);
    const used = JSON.parse(await a.evaluate('JSON.stringify(window.__sonde.read())'));
    return {
      ...used,
      noeuds: await a.evaluate(`document.querySelectorAll('*').length`),
      memoire_mo: memory(),
    };
  };
  for (let cycle = 1; cycle <= +cycles; cycle++) {
    const name = names[cycle % 2];
    await click('Reprendre ' + name);
    await a.until(
      `document.querySelector('.canvas-toolbar h2')?.textContent===${JSON.stringify(name)}&&document.querySelector('.plates-preview-canvas canvas')`,
    );
    if (steps.includes('3d')) {
      await click('Motif');
      await click('3D · masse & contraintes');
      await a.until(`document.querySelector('.view3d-canvas canvas')`);
      await a.run(`document.querySelectorAll('.view3d details').forEach(d=>d.open=true)`);
      await a.until(`document.querySelector('select[aria-label="Matière de l’aperçu"]')`);
      for (const family of steps.includes('matiere') ? ['inox', 'zinc', 'corten'] : []) {
        await choose('Matière de l’aperçu', family);
        await sleep(400);
      }
      for (let change = 1; cycle === +cycles && change <= changes; change++) {
        await choose('Matière de l’aperçu', ['inox', 'zinc', 'corten'][(change - 1) % 3]);
        await sleep(700);
        if (change % 6) continue;
        const { textures, tampons, memoire_mo } = await sample();
        out.meme_vue.push({ changement: change, textures, tampons, memoire_mo });
        console.error('même vue', change, textures, 'textures', tampons, 'tampons', JSON.stringify(memoire_mo));
      }
      for (const scene of steps.includes('jardin') ? ['garden', 'studio'] : []) {
        await choose('Ambiance 3D', scene);
        await sleep(400);
      }
    }
    out.rendu ??= await a.run(
      `const gl=document.querySelector('.view3d-canvas canvas')?.getContext('webgl2');if(!gl)return;const e=gl.getExtension('WEBGL_debug_renderer_info');return gl.getParameter(e?e.UNMASKED_RENDERER_WEBGL:gl.RENDERER)`,
    );
    const ouvert = await sample();
    await click('Bibliothèque');
    await a.until(`document.querySelector('[aria-label^="Reprendre "]:not([disabled])')`);
    const ferme = await sample();
    out.cycles.push({ cycle, ouvert, ferme });
    if (cycle < 3 || cycle % 5 === 0)
      for (const [state, x] of Object.entries({ ouvert, ferme }))
        console.error(
          cycle,
          state,
          x.contextes,
          'contextes',
          x.contextes_hors_page,
          'hors page',
          x.textures,
          'textures',
          x.textures_mo,
          'Mo',
          x.tampons,
          'tampons',
          x.abonnements,
          'abonnements',
          x.workers,
          'workers',
          x.noeuds,
          'nœuds',
          JSON.stringify(x.memoire_mo),
        );
  }
  await a.command('Heap.enable');
  await a.command('Heap.gc');
  await sleep(1500);
  out.apres_ramassage = await sample();
  out.alertes = await a.run(`return [...document.querySelectorAll('[role=alert]')].map(x=>x.innerText)`);
  console.error('après ramassage', JSON.stringify(out.apres_ramassage), out.alertes);
} catch (error) {
  await a.shot(`${folder}/erreur-${label}.png`);
  console.error(String(error));
} finally {
  writeFileSync(`${folder}/natif-${label}.json`, JSON.stringify(out, null, 1));
  a.stop();
}
process.exit(0);
