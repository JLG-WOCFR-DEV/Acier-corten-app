/** Integration recipe: real Python worker, no solver and no user project. */
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';
import assert from 'node:assert/strict';
import { createEffectWorkerTransport, createSerializedWorkerDriver } from '../src/services/workerService.ts';

const repository = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const python = process.env.ACIER_CORTEN_BASE_PYTHON || join(repository, '.venv/bin/python');
const temporary = mkdtempSync(join(tmpdir(), 'acier-effect-read-'));
const output = process.argv[2];
const timings = { direct: [], effect: [] };
let receive = null,
  subscriptions = 0,
  released = 0,
  progress = 0;
const raw = {
  request(payload) {
    return new Promise((yes, no) => {
      const child = spawn(python, ['-I', '-u', '-m', 'oxypanel.desktop_worker'], { cwd: repository });
      let stdout = '';
      child.stdout.on('data', (bytes) => {
        stdout += bytes;
      });
      child.stderr.resume();
      child.on('error', no);
      child.on('close', (code) => {
        try {
          const events = stdout
            .trim()
            .split('\n')
            .filter(Boolean)
            .map((line) => JSON.parse(line));
          for (const event of events) if (event.event === 'progress') receive?.(event.data);
          const failed = events.find((event) => event.event === 'error');
          if (failed) return no(JSON.stringify({ kind: 'worker_error', ...failed.data }));
          const result = events.find((event) => event.event === 'result');
          if (code !== 0 || !result) return no(Error('Python worker returned no successful result'));
          yes(result.data);
        } catch (error) {
          no(error);
        }
      });
      child.stdin.end(JSON.stringify(payload));
    });
  },
  async listen(callback) {
    subscriptions++;
    receive = callback;
    return () => {
      released++;
      receive = null;
    };
  },
  async cancel() {
    throw Error('No calculation is started in this read-only recipe');
  },
};
const cleanupErrors = [];
const transport = createEffectWorkerTransport(createSerializedWorkerDriver(raw), (error) =>
  cleanupErrors.push(String(error)),
);
try {
  execFileSync(
    python,
    [
      '-I',
      '-c',
      [
        'from pathlib import Path',
        'from oxypanel import projects',
        'import sys',
        'base=Path(sys.argv[1]);source=base/"source.svg"',
        'source.write_text(\'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M20 20H40V50H20Z"/></svg>\')',
        'projects.new_project(base/"project",source,{"panel_width_mm":100,"panel_height_mm":200})',
        'projects.analyze_project(base/"project")',
      ].join('\n'),
      temporary,
    ],
    { cwd: repository },
  );
  const payload = { operation: 'open_project', path: join(temporary, 'project') };
  let direct;
  for (let i = 0; i < 3; i++) {
    const start = performance.now();
    direct = await raw.request(payload);
    timings.direct.push(performance.now() - start);
  }
  transport.mount();
  const stop = await transport.listen(() => {
    progress++;
  });
  let decoded;
  for (let i = 0; i < 3; i++) {
    const start = performance.now();
    decoded = await transport.request(payload);
    timings.effect.push(performance.now() - start);
    assert.deepEqual(decoded, direct);
  }
  assert.equal(decoded.project.settings.panel_width_mm, 100);
  assert.equal(decoded.panels[0].metrics.holes, 1);
  assert.equal(progress, 3);
  stop();
  transport.dispose();
  for (let i = 0; i < 50 && released !== 1; i++) await new Promise((done) => setImmediate(done));
  assert.equal(subscriptions, 1);
  assert.equal(released, 1);
  assert.deepEqual(cleanupErrors, []);
  const result = {
    real_worker: true,
    operation: 'open_project',
    requests_direct: 3,
    requests_effect: 3,
    progress_events: progress,
    subscriptions,
    released,
    snapshot_equal: true,
    timings_ms: timings,
    payload_bytes: Buffer.byteLength(JSON.stringify(direct)),
    solvers_run: false,
    timing_scope: 'three sequential Python process launches per path; descriptive sample, no performance gain asserted',
  };
  if (output) {
    mkdirSync(dirname(output), { recursive: true });
    writeFileSync(output, JSON.stringify(result, null, 2) + '\n');
  }
  console.log(JSON.stringify(result));
} finally {
  transport.dispose();
  rmSync(temporary, { recursive: true, force: true });
}
