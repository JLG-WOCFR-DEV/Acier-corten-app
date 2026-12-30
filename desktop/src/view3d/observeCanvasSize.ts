// CSS sizes the host. Update the drawing buffer after layout, once per frame.
export function observeCanvasSize(
  host: HTMLElement,
  apply: (width: number, height: number, ratio: number) => void,
  maxPixelRatio: number | (() => number) = 2,
) {
  let width = 0;
  let height = 0;
  let pixelRatio = 0;
  let pending = 0;
  let resolution: MediaQueryList | undefined;
  function measure() {
    pending = 0;
    const w = host.clientWidth;
    const h = host.clientHeight;
    const cap = typeof maxPixelRatio === 'function' ? maxPixelRatio() : maxPixelRatio;
    const ratio = Math.min(globalThis.devicePixelRatio || 1, Math.max(1, cap));
    if (w === width && h === height && ratio === pixelRatio) return;
    width = w;
    height = h;
    pixelRatio = ratio;
    if (w && h) apply(w, h, ratio);
  }
  function schedule() {
    if (!pending) pending = requestAnimationFrame(measure);
  }
  function watchResolution() {
    resolution?.removeEventListener('change', watchResolution);
    resolution = globalThis.matchMedia?.(`(resolution: ${globalThis.devicePixelRatio || 1}dppx)`);
    resolution?.addEventListener('change', watchResolution);
    schedule();
  }
  measure();
  const observer = new ResizeObserver(schedule);
  observer.observe(host);
  watchResolution();
  return () => {
    observer.disconnect();
    resolution?.removeEventListener('change', watchResolution);
    cancelAnimationFrame(pending);
  };
}
