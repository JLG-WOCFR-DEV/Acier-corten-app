/* Blocking preference for oxypanel.theme. Same decisions as shellContract.ts. No worker, no project file. */
(function () {
  var key = 'oxypanel.theme';
  var stored = null;
  var readable = true;
  try {
    stored = localStorage.getItem(key);
  } catch (e) {
    readable = false;
  }
  var theme = stored === 'light' || stored === 'dark' || stored === 'system' ? stored : 'system';
  if (readable && stored !== null && theme !== stored) {
    try {
      localStorage.setItem(key, 'system');
    } catch (e) {}
  }
  var dark = false;
  try {
    dark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  } catch (e) {}
  var resolved = theme === 'system' ? (dark ? 'dark' : 'light') : theme;
  var root = document.documentElement;
  root.classList.remove('light', 'dark');
  root.classList.add(resolved);
  root.setAttribute('data-theme', theme);
  root.style.colorScheme = resolved;
})();
