/** Browser-only helpers. Recipes run from their own Vite fixture page. */
export const tick = () => new Promise((resolve) => requestAnimationFrame(() => resolve()));
export async function until(read, description = 'fixture did not settle') {
  for (const deadline = performance.now() + 10000; performance.now() < deadline;) {
    if (read()) return;
    await tick();
  }
  throw Error(description);
}
export function assertions() {
  const checks = [];
  const check = (name, condition) => {
    if (!condition) throw Error(name);
    checks.push(name);
  };
  return { check, result: (extra) => ({ passed: checks.length, checks, native: false, ...extra }) };
}
export function button(name, root = document) {
  return [...root.querySelectorAll('button')].find(
    (node) =>
      node.getClientRects().length && (node.textContent.trim() === name || node.getAttribute('aria-label') === name),
  );
}
export async function click(name, root = document) {
  const node = button(name, root);
  if (!node || node.disabled) throw Error('Unavailable command: ' + name);
  node.click();
  await tick();
}
/** Open a collapsed `<details>` group by its summary, as a user would, so its commands become visible. */
export async function expand(summary, root = document) {
  const group = [...root.querySelectorAll('details')].find(
    (node) => node.querySelector(':scope > summary')?.textContent.trim() === summary,
  );
  if (!group) throw Error('Missing group: ' + summary);
  if (!group.open) group.querySelector(':scope > summary').click();
  await until(() => group.open);
}
export function field(name, root = document) {
  return [...root.querySelectorAll('label')]
    .find((node) => node.textContent.includes(name))
    ?.querySelector('input,select,textarea');
}
export async function enter(node, value) {
  if (!node) throw Error('Missing input');
  const prototype =
    node instanceof HTMLSelectElement
      ? HTMLSelectElement.prototype
      : node instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, String(value));
  node.dispatchEvent(new Event(node instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }));
  await tick();
}
export function captureBrowserErrors() {
  const errors = [];
  window.addEventListener('error', (event) => errors.push(String(event.error ?? event.message)));
  window.addEventListener('unhandledrejection', (event) => errors.push(String(event.reason)));
  const original = console.error;
  console.error = (...args) => {
    errors.push(args.map(String).join(' '));
    original.apply(console, args);
  };
  return errors;
}
