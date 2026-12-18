// Smoke tests for map.html: the page must start without JavaScript errors
// in both the normal (MQTT) mode and Ship Eco mode.
//
// The site is served from disk under a fake origin. Leaflet comes from the
// local npm package, and every other external request (AIS, weather, tiles,
// fonts) is aborted, so the tests never depend on third-party services.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const ORIGIN = 'http://ais.test';
const LEAFLET = path.dirname(require.resolve('leaflet/dist/leaflet.js'));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json' };

async function openMap(page, { eco }) {
  const errors = [];
  const restCalls = [];
  page.on('pageerror', e => errors.push(e.message));

  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === ORIGIN) {
      const file = path.join(ROOT, decodeURIComponent(url.pathname));
      if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404 });
      return route.fulfill({ body: fs.readFileSync(file), contentType: TYPES[path.extname(file)] || 'application/octet-stream' });
    }
    if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\/1\.9\.4\/leaflet\.min\.(js|css)$/.test(url.pathname)) {
      const name = url.pathname.endsWith('.js') ? 'leaflet.js' : 'leaflet.css';
      return route.fulfill({ path: path.join(LEAFLET, name) });
    }
    if (url.hostname === 'meri.digitraffic.fi' && url.pathname.startsWith('/api/ais/v1/')) restCalls.push(url.pathname);
    return route.abort();
  });

  await page.addInitScript(isEco => {
    localStorage.setItem('aisb-eco', isEco ? '1' : '0');
    // Stub the WebSocket so normal mode does not try to reach the MQTT broker.
    window.WebSocket = class { constructor() { setTimeout(() => this.onclose && this.onclose(), 0); } send() {} close() {} };
  }, eco);

  await page.goto(ORIGIN + '/map.html');
  return { errors, restCalls };
}

for (const eco of [false, true]) {
  test(`map starts without errors (Ship Eco ${eco ? 'on' : 'off'})`, async ({ page }) => {
    const { errors, restCalls } = await openMap(page, { eco });
    await expect(page.locator('#eco')).toHaveText(eco ? 'Ship Eco: ON' : 'Ship Eco: OFF');
    // The first AIS request is made in both modes; in Eco mode it comes from ecoPoll.
    await expect.poll(() => restCalls.some(p => p.endsWith('/locations'))).toBe(true);
    // With the data source unreachable the status must say so, not stay on "Connecting…".
    await expect(page.locator('#st')).not.toHaveText(/Connecting|Loading/, { timeout: 10_000 });
    if (eco) await expect(page.locator('#st')).toContainText('Eco');
    expect(errors).toEqual([]);
  });
}
