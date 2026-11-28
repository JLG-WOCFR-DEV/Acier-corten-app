// Measure the first drawn frame after mounting the native Plate3D with a verified view payload.
import { spawn } from 'node:child_process';
import { copyFile, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const [geometry, result, destination] = process.argv.slice(2);
if (!destination) throw Error('Provide geometry.json, result.json and a new output file.');
const root = fileURLToPath(new URL('../', import.meta.url));
const fixture = await mkdtemp(join(root, 'claustra-frames-'));
const profile = await mkdtemp(join(tmpdir(), 'claustra-chromium-'));
let browser, server, timer;
try {
  for (const [file, path] of [
    ['geometry', geometry],
    ['result', result],
  ]) {
    await copyFile(path, join(fixture, file + '.json'));
  }
  await writeFile(
    join(fixture, 'index.html'),
    '<html><head><meta charset="UTF-8"></head><body><main id="plate"></main><script type="module" src="./view.tsx"></script></body></html>',
  );
  await writeFile(
    join(fixture, 'view.tsx'),
    `
import React from 'react';
import {createRoot} from 'react-dom/client';
import {flushSync} from 'react-dom';
import Plate3D from '../src/Plate3D';
import geometry from './geometry.json';
import result from './result.json';
const style = document.createElement('style');
style.textContent = '.view3d-canvas{width:640px;height:480px}';
document.head.append(style);
const root = createRoot(document.querySelector('main'));
const frame = () => new Promise(resolve=>requestAnimationFrame(resolve));
let draws = 0;
const proto = WebGL2RenderingContext.prototype;
for(const name of ['drawElements','drawArrays']){
  const original = proto[name];
  proto[name] = function(...args){const value=original.apply(this,args); if(this.canvas.isConnected) draws++; return value};
}
async function collect(){
  let report = {user_agent:navigator.userAgent, repetitions:20, geometry:[], result:[]};
  for(let i=0;i<21;i++) for(const [key,data] of [['geometry',geometry],['result',result]]){
    const start = performance.now(), prior = draws;
    flushSync(()=>root.render(<Plate3D data={data} unsaved={false} amplification={data.kind==='geometry'?1:5}/>));
    while(draws===prior) { if(performance.now()-start>10000) throw Error('Aucune trame WebGL'); await frame(); }
    await frame();
    (i?report[key]:(report.first ??= [] )).push(performance.now()-start);
  }
  return report;
}
collect().then(report=>fetch('/pilot-report',{method:'POST',body:JSON.stringify(report)})).catch(e=>fetch('/pilot-report',{method:'POST',body:JSON.stringify({error:String(e)})}));
`,
  );
  let publish;
  const received = new Promise((resolve, reject) => {
    publish = resolve;
    timer = setTimeout(() => reject(Error('Délai de mesure dépassé.')), 120000);
  });
  server = await createServer({
    root,
    logLevel: 'error',
    server: { host: '127.0.0.1', port: 0 },
    plugins: [
      {
        name: 'pilot-metrics',
        configureServer(s) {
          s.middlewares.use('/pilot-report', async (req, res) => {
            const chunks = [];
            for await (const chunk of req) chunks.push(chunk);
            res.end();
            publish(JSON.parse(Buffer.concat(chunks)));
          });
        },
      },
    ],
  });
  await server.listen();
  const url = 'http://127.0.0.1:' + server.httpServer.address().port + '/' + fixture.split('/').pop() + '/index.html';
  browser = spawn(
    process.env.CHROMIUM ?? 'chromium',
    [
      '--headless',
      '--no-sandbox',
      '--use-gl=angle',
      '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--disable-dev-shm-usage',
      '--window-size=1280,960',
      '--user-data-dir=' + profile,
      url,
    ],
    { stdio: 'ignore' },
  );
  const metrics = await received;
  if (metrics.error) throw Error(metrics.error);
  for (const key of ['geometry', 'result']) {
    const sorted = [...metrics[key]].sort((a, b) => a - b);
    metrics[key + '_ms'] = { p50: (sorted[9] + sorted[10]) / 2, p95: sorted[18] };
  }
  await writeFile(
    destination,
    JSON.stringify(
      {
        ...metrics,
        date_utc: new Date().toISOString(),
        scope:
          'Verified payload already in memory, alternating Plate3D geometry/result; frame after WebGL draw; headless Chromium SwiftShader, no solve or IPC',
        peak_normal: JSON.parse(await readFile(result, 'utf8')).peak_normal,
      },
      null,
      2,
    ) + '\n',
    { flag: 'wx' },
  );
} finally {
  clearTimeout(timer);
  if (browser?.pid && browser.exitCode === null) {
    const closed = new Promise((resolve) => browser.once('exit', resolve));
    browser.kill('SIGTERM');
    await closed;
  }
  await server?.close();
  await rm(fixture, { recursive: true, force: true });
  await rm(profile, { recursive: true, force: true });
}
