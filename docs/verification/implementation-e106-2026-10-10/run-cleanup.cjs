const { chromium } = require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (error) => errors.push(String(error)));
    await page.goto('http://127.0.0.1:5173/tests/workbenchEffect.fixture.html');
    await page.locator('[aria-label="Épaisseur de la copie"]').waitFor();
    const result = await page.evaluate(async () => {
      const basic = await (await import('/tests/workbenchEffect.browser.mjs')).exerciseWorkbenchEffect();
      const { fixtureControl: control } = await import('/tests/workbenchEffect.fixture.tsx');
      const pause = () => new Promise((resolve) => setTimeout(resolve, 70));
      const check = (name, condition) => { if (!condition) throw Error(name); basic.checks.push(name); };
      for (let iteration = 0; iteration < 8; iteration++) {
        document.getElementById('toggle-session').click();
        await pause();
        for (const listener of control.listeners) listener.resolve(() => { listener.stopped = true; });
        await pause();
        check(`all subscriptions released on repeated close ${iteration + 1}`, control.listeners.every((listener) => listener.stopped));
        document.getElementById('toggle-session').click();
        await pause();
        for (const listener of control.listeners) listener.resolve(() => { listener.stopped = true; });
        await pause();
        check(`one subscription after repeated mount ${iteration + 1}`, control.listeners.filter((listener) => !listener.stopped).length === 1);
      }
      document.getElementById('toggle-session').click();
      await pause();
      check('final close releases every subscription', control.listeners.every((listener) => listener.stopped));
      check('repeated mounts produce no cleanup errors', control.cleanupErrors.length === 0);
      return { ...basic, passed: basic.checks.length, repeated_mounts: 8, subscriptions: control.listeners.length, subscriptions_remaining: control.listeners.filter((listener) => !listener.stopped).length };
    });
    if (errors.length) throw Error(errors.join('\n'));
    result.page_errors = errors;
    fs.writeFileSync('docs/verification/implementation-e106-2026-10-10/cleanup-browser-checks.json', JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify(result));
  } finally { await browser.close(); }
})().catch((error) => { console.error(error); process.exit(1); });
