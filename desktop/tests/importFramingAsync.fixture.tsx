// Real dialog and service, delayed transport: regression cases from the November 12 review.
import { createRoot } from 'react-dom/client';
import ImportFramingDialog from '../src/ImportFramingDialog';
import type { WorkerData, WorkerTransport } from '../src/workerSession';

type Call = { payload: WorkerData; resolve: (value: WorkerData) => void; reject: (error: Error) => void };
const calls: Call[] = [];
const sha = 'a'.repeat(64);
const root = createRoot(document.getElementById('root')!);
const transport: WorkerTransport = {
  request: (payload) => new Promise((resolve, reject) => calls.push({ payload, resolve, reject })),
  cancel: async () => undefined,
  listen: async () => () => undefined,
};
const image =
  'data:image/svg+xml,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect x="40" y="30" width="10" height="10"/></svg>',
  );
function show(key: string, scale = 1) {
  calls.length = 0;
  root.render(
    <ImportFramingDialog
      key={key}
      input={{ width: 200, height: 100, image, invert: false, kind: 'svg' }}
      base={{ path: '/temporary-test-project', updated_utc: '2026-11-12', source_sha256: sha }}
      dimensions={{ panel_width_mm: 200 * scale, panel_height_mm: 100 * scale, panels: 1, gap_mm: 0 }}
      saved={{ mode: 'place', position_x: 0.5, position_y: 0.5, zoom: 1, margin: 0, motif: 'cut' }}
      thickness={3}
      busy={false}
      error=""
      gapsTransport={transport}
      onClose={() => {}}
      onApply={async () => true}
    />,
  );
}
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(condition: () => boolean) {
  for (const deadline = Date.now() + 10_000; Date.now() < deadline;) {
    if (condition()) return;
    await pause(20);
  }
  throw Error(`Dialog timed out: ${status()}; ${calls.length} requests`);
}
function resolve(index: number, threshold = 8) {
  const { payload } = calls[index];
  calls[index].resolve({
    status: 'available',
    source_sha256: sha,
    motif: payload.motif,
    reach: payload.reach,
    thresholds: { bridge_mm: threshold, border_mm: threshold, hole_mm: 3, provisional: true },
    pieces: 1,
    islands: 0,
    truncated: false,
    cutouts: { count: 0, bounds: [], width: [], outline_gap: null, outline_point: null },
    pairs: { count: 0, first: [], second: [], gap: [], point: [] },
  });
}
const status = () => document.querySelector('.framing-gaps')?.textContent ?? '';
const ready = () => status().includes('Estimation :');
const clickRole = (index: number) =>
  (document.querySelectorAll('.framing-role input')[index] as HTMLInputElement).click();
const retry = () => (document.querySelector('.framing-gaps button') as HTMLButtonElement).click();
function resize(width: number) {
  const field = [...document.querySelectorAll('label')]
    .find((el) => el.textContent?.includes('Largeur du motif'))!
    .querySelector('input')!;
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(field, String(width));
  field.dispatchEvent(new Event('input', { bubbles: true }));
  field.dispatchEvent(new Event('change', { bubbles: true }));
}
const snapshot = () => ({ requests: calls.map(({ payload }) => payload), status: status() });

(window as any).framingAsync = async (scenario: string) => {
  show(scenario, scenario === 'rounding' ? 0.576 : 1);
  await until(() => calls.length === 1);
  if (scenario === 'roles' || scenario === 'late-cut') {
    clickRole(1);
    await until(() => calls.length === 2);
    if (scenario === 'roles') resolve(0);
    resolve(1);
    await until(ready);
    clickRole(0);
    await pause(400);
    if (scenario === 'late-cut') resolve(0);
    await until(ready);
    await pause(400);
    return snapshot();
  }
  if (scenario === 'failed-first') {
    calls[0].reject(Error('first read failed'));
    await until(() => status().includes('indisponible'));
    await pause(600);
    const failed = snapshot();
    retry();
    await until(() => calls.length === 2);
    resolve(1);
    await until(ready);
    return { failed, recovered: snapshot() };
  }
  if (scenario === 'failed-other-role') {
    clickRole(1);
    await until(() => calls.length === 2);
    resolve(1);
    await until(ready);
    calls[0].reject(Error('cut read superseded in the worker queue'));
    await pause(400);
    const otherRole = snapshot();
    clickRole(0);
    await until(() => status().includes('indisponible'));
    const failed = snapshot();
    retry();
    await until(() => calls.length === 3);
    resolve(2);
    await until(ready);
    return { otherRole, failed, recovered: snapshot() };
  }
  if (scenario === 'rounding') {
    resolve(0, 20);
    await until(ready);
    await pause(600);
    return snapshot();
  }
  resolve(0);
  await until(ready);
  resize(40);
  await until(() => calls.length === 2);
  calls[1].reject(Error('Simulated preview_timeout'));
  await until(() => status().includes('indisponible'));
  await pause(600);
  const failed = snapshot();
  // The old table still serves the covered size; returning to the failed size must not loop.
  resize(200);
  await until(ready);
  const covered = snapshot();
  resize(40);
  await until(() => status().includes('indisponible'));
  await pause(600);
  const beforeRetry = snapshot();
  retry();
  await until(() => calls.length === 3);
  resolve(2);
  await until(ready);
  await pause(600);
  return { failed, covered, beforeRetry, recovered: snapshot() };
};
