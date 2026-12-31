/** Browser regression check for rendered text, fields and their theme surfaces.
 * Run against the app with import('/tests/themeContrast.browser.mjs').
 * Scientific images/canvases and disabled controls require separate checks.
 */
export function auditTextContrast(root = document.body, {focus = false} = {}) {
  // Sample final colors, rather than an intermediate theme/hover transition.
  for (const animation of document.getAnimations()) {
    if (animation.effect?.getComputedTiming().iterations !== Infinity) animation.finish();
  }
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const context = canvas.getContext('2d', {willReadFrequently: true});
  const colors = new Map();
  const rgba = color => {
    if (!colors.has(color)) {
      context.clearRect(0, 0, 1, 1);
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      colors.set(color, [...context.getImageData(0, 0, 1, 1).data].map((v, i) => i === 3 ? v / 255 : v));
    }
    return colors.get(color);
  };
  const over = (front, back) => front.slice(0, 3).map((v, i) => v * front[3] + back[i] * (1 - front[3])).concat(1);
  const luminance = color => color.slice(0, 3).map(v => {
    v /= 255;
    return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  }).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
  const background = element => {
    const ancestors = [];
    for (let p = element; p; p = p.parentElement) ancestors.push(p);
    let result = [255, 255, 255, 1];
    for (const p of ancestors.reverse()) result = over(rgba(getComputedStyle(p).backgroundColor), result);
    return result;
  };
  const visible = element => {
    for (let p = element; p; p = p.parentElement) {
      const style = getComputedStyle(p);
      if (style.display === 'none' || style.visibility !== 'visible') return false;
      if (p.tagName === 'DETAILS' && !p.open && !p.querySelector(':scope > summary')?.contains(element)) return false;
      if (p.tagName === 'DIALOG' && !p.open) return false;
    }
    return !element.closest('[hidden],.sr-only');
  };
  const failures = [];
  // The edge of a field and the focus outline, against what surrounds them: 3:1.
  const marks = [];
  let checked = 0, marked = 0;
  const contrast = (a, b) => (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
  const mark = (element, color, what) => {
    const around = background(element.parentElement), ratio = contrast(luminance(over(rgba(color), around)), luminance(around));
    marked++;
    if (ratio < 3) marks.push({what, tag: element.tagName, classes: element.className, ratio: Number(ratio.toFixed(2))});
  };
  const check = (element, text, color) => {
    const style = getComputedStyle(element), bg = background(element);
    let opacity = 1;
    for (let p = element; p; p = p.parentElement) opacity *= Number(getComputedStyle(p).opacity);
    const foreground = rgba(color), fg = over([...foreground.slice(0, 3), foreground[3] * opacity], bg);
    const a = luminance(fg), b = luminance(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    const size = parseFloat(style.fontSize), weight = Number(style.fontWeight);
    const minimum = size >= 24 || (size >= 18.667 && weight >= 700) ? 3 : 4.5;
    checked++;
    if (ratio < minimum) failures.push({
      text: text.slice(0, 100), tag: element.tagName, classes: element.className,
      ratio: Number(ratio.toFixed(2)), minimum,
      foreground: fg.slice(0, 3).map(Math.round), background: bg.slice(0, 3).map(Math.round),
    });
  };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const element = node.parentElement, text = node.textContent.trim();
    if (!text || !element || !visible(element) || element.closest('script,style,option,svg,.motif-picture,:disabled,[data-disabled],[aria-disabled=true]')) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const rect = range.getBoundingClientRect();
    if (rect.width && rect.height) check(element, text, getComputedStyle(element).color);
  }
  for (const element of root.querySelectorAll('input:not([type=checkbox]):not([type=radio]),textarea,select')) {
    const rect = element.getBoundingClientRect();
    if (!visible(element) || !rect.width || !rect.height || element.closest(':disabled,[data-disabled],[aria-disabled=true]')) continue;
    const placeholder = !element.value && element.placeholder;
    const style = getComputedStyle(element, placeholder ? '::placeholder' : null);
    check(element, element.value || placeholder || 'field', style.color);
    const edge = getComputedStyle(element);
    if (parseFloat(edge.borderTopWidth) && !element.closest('.sr-only')) mark(element, edge.borderTopColor, 'edge');
  }
  if (focus) {
    const before = document.activeElement;
    for (const element of root.querySelectorAll('button,input,select,summary,textarea,[role=separator]')) {
      const rect = element.getBoundingClientRect();
      if (!visible(element) || !rect.width || !rect.height || element.matches(':disabled,[tabindex="-1"]')) continue;
      element.focus({preventScroll: true});
      if (document.activeElement !== element) continue;
      const style = getComputedStyle(element);
      if (style.outlineStyle === 'none' || parseFloat(style.outlineWidth) < 2) marks.push({what: 'focus', tag: element.tagName, classes: element.className, ratio: 0});
      else mark(element, style.outlineColor, 'focus');
    }
    before?.focus?.({preventScroll: true});
  }
  return {theme: document.documentElement.className, checked, failures, marked, marks};
}
