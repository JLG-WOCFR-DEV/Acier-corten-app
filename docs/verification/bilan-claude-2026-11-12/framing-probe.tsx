// Diagnostic fixture copied temporarily into desktop/tests by reproduce_browser.mjs.
import { createRoot } from 'react-dom/client';
import ImportFramingDialog from '../src/ImportFramingDialog';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

const calls: any[] = [];
const sha = 'a'.repeat(64);
const root = createRoot(document.getElementById('root')!);
const transport = {
  request: (payload: any) => new Promise((resolve, reject) => calls.push({ payload, resolve, reject })),
  cancel: async () => undefined,
  listen: async () => () => undefined,
};
const image = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect x="40" y="30" width="10" height="10"/></svg>');
function show(key: string, scale = 1) {
  calls.length = 0;
  root.render(<ImportFramingDialog key={key}
    input={{ width: 200, height: 100, image, invert: false, kind: 'svg' }}
    base={{ path: '/temporary-review-project', updated_utc: '2026-11-12', source_sha256: sha }}
    dimensions={{ panel_width_mm: 200 * scale, panel_height_mm: 100 * scale, panels: 1, gap_mm: 0 }}
    saved={{ mode: 'place', position_x: .5, position_y: .5, zoom: 1, margin: 0, motif: 'cut' }}
    thickness={3} busy={false} error="" gapsTransport={transport}
    onClose={() => {}} onApply={async () => true} />);
}
const pause = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));
async function until(condition: () => boolean) {
  for (let i = 0; i < 500; i++) {
    if (condition()) return;
    await pause(20);
  }
  throw Error('Diagnostic timed out');
}
function resolve(index: number, threshold = 8) {
  const { payload } = calls[index];
  calls[index].resolve({
    status: 'available', source_sha256: sha, motif: payload.motif, reach: payload.reach,
    thresholds: { bridge_mm: threshold, border_mm: threshold, hole_mm: 3, provisional: true },
    pieces: 1, islands: 0, truncated: false,
    cutouts: { count: 0, bounds: [], width: [], outline_gap: null, outline_point: null },
    pairs: { count: 0, first: [], second: [], gap: [], point: [] },
  });
}
const status = () => document.querySelector('.framing-gaps')?.textContent;
const clickRole = (index: number) => (document.querySelectorAll('.framing-role input')[index] as HTMLInputElement).click();

(window as any).review = async () => {
  show('role-race');
  await until(() => calls.length === 1);
  clickRole(1);
  await until(() => calls.length === 2);
  resolve(0);
  resolve(1);
  await until(() => status()?.includes('Estimation :') ?? false);
  clickRole(0);
  await pause(900);
  const roleRace = { requests: calls.map(c => c.payload), finalRole: 'cut', finalStatus: status() };

  show('failed-expansion');
  await until(() => calls.length === 1);
  resolve(0);
  await until(() => status()?.includes('Estimation :') ?? false);
  const field = [...document.querySelectorAll('label')].find(el => el.textContent?.includes('Largeur du motif'))!.querySelector('input')!;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!;
  setter.call(field, '40');
  field.dispatchEvent(new Event('input', { bubbles: true }));
  field.dispatchEvent(new Event('change', { bubbles: true }));
  await until(() => calls.length === 2);
  calls[1].reject(new Error('Simulated preview_timeout'));
  await pause(900);
  const failedExpansion = { requests: calls.map(c => c.payload), finalStatus: status() };
  show('rounding', 0.576);
  await until(() => calls.length === 1);
  resolve(0, 20);
  await pause(900);
  const rounding = { requests: calls.map(c => c.payload), scale: 0.576,
    physicalReach: calls[0].payload.reach * 0.576, finalStatus: status() };
  return { roleRace, failedExpansion, rounding };
};
