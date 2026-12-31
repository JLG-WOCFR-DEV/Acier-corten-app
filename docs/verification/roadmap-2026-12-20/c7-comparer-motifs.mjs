import { launch } from './c7-banc-natif.mjs';
import { writeFileSync } from 'node:fs';
// Usage: node c7-comparer-motifs.mjs <binary> <label> <work folder> [motifs per collection]; PY names the interpreter.
const [bin, label, folder, limit] = process.argv.slice(2);
const h = folder + '/';
const a = await launch(bin, {
  home: h + 'home-' + label,
  python: process.env.PY,
  port: 9341,
});
const out = { motifs: {} };
try {
  await a.until(`document.querySelectorAll('.motif-card').length===23`);
  out.reseau = await a.run(`try{await fetch('https://example.com');return 'ouvert'}catch(e){return 'coupé'}`);
  for (const collection of ['atelier', 'technical', 'examples']) {
    const tab = { technical: 'Tests techniques', examples: 'Historiques' }[collection];
    if (tab) {
      await a.run(
        `[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===${JSON.stringify(tab)}).click()`,
      );
      await a.until(`document.querySelector('.motif-library').dataset.collection===${JSON.stringify(collection)}`);
    }
    const titles = await a.run(`return [...document.querySelectorAll('.motif-card h2')].map(x=>x.textContent)`);
    for (const title of titles.slice(0, limit ? +limit : 99)) {
      const t = performance.now();
      await a.run(
        `const c=[...document.querySelectorAll('.motif-card')].find(c=>c.querySelector('h2').textContent===${JSON.stringify(title)});c.querySelector('.motif-image-button').click()`,
      );
      await a.until(
        `[...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Aperçu rapide poids propre'&&!b.disabled)`,
      );
      await a.run(
        `[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Aperçu rapide poids propre').click()`,
      );
      await a.until(`document.querySelector('.browser-mechanics h1')`);
      // Finished: a displacement or an alert is shown and nothing runs; or 6 s without change (parts without support).
      for (let same = 0, last = '', begin = performance.now(); ;) {
        const x = await a.run(`return document.querySelector('.browser-mechanics .study-preview-info').innerText`);
        const busy = /Préparation du calcul|Mise en poids|Retrait du poids|Chargement/.test(x);
        const done = /Déplacement maximal\s+[\d]/.test(x);
        same = !busy && x === last ? same + 1 : 0;
        last = x;
        if (!busy && (done ? same >= 2 : same >= 24)) break;
        if (performance.now() - begin > 240000) throw Error('délai ' + title);
        await new Promise((r) => setTimeout(r, 250));
      }
      const text = await a.run(`return document.querySelector('.browser-mechanics .study-preview-info').innerText`);
      out.motifs[collection + ':' + title] = {
        s: +((performance.now() - t) / 1000).toFixed(1),
        alerte: await a.run(`return document.querySelector('.browser-mechanics [role=alert]')?.innerText??null`),
        text,
      };
      process.stderr.write(title + ' ');
      await a.run(
        `[...document.querySelectorAll('.browser-mechanics button')].find(b=>b.textContent==='Retour à la bibliothèque').click()`,
      );
      await a.until(`document.querySelector('.motif-card')`);
    }
  }
  await a.shot(h + label + '.png');
} finally {
  writeFileSync(h + 'parity-' + label + '.json', JSON.stringify(out, null, 1));
  a.stop();
}
process.exit(0);
