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

for (const eco of [false, true]) test(`Open Waters adds ships outside Finland (Ship Eco ${eco ? 'on' : 'off'})`, async ({ page }) => {
  await page.addInitScript(() => {
    // Stub EventSource: one numeric-type report with a nanosecond timestamp, one named report in epoch seconds.
    window.EventSource = class {
      constructor(url) {
        this.url = url; this.readyState = 0;
        setTimeout(() => {
          this.readyState = 1; this.onopen && this.onopen();
          const frames = [
            { type: 'welcome' },
            { type: 'event', mmsi: 232000001, msg_type: 1, lat: 50.6, lon: 0.5, time: Date.now() * 1e6, message: { Sog: 14, Cog: 200, TrueHeading: 201 } },
            { type: 'event', mmsi: 232000002, msg_type: 'PositionReport', lat: 50.7, lon: 0.2, time: Math.floor(Date.now() / 1000), message: { Sog: 3 } },
          ];
          for (const f of frames) this.onmessage && this.onmessage({ data: JSON.stringify(f) });
        }, 0);
      }
      addEventListener() {} close() { this.readyState = 2; }
    };
  });
  const { errors } = await openMap(page, { eco });
  // In Eco the snapshot is taken and the stream closed after 3 quiet seconds.
  await expect(page.locator('#st')).toContainText(eco ? 'Europe AIS: Eco, 2 ships' : 'Europe AIS: live, 2 ships', { timeout: 10_000 });
  expect(errors).toEqual([]);
});

test('search finds a ship anywhere through Open Waters AIS and shows it', async ({ page }) => {
  const { errors } = await openMap(page, { eco: false });
  const queries = [];
  // Registered after openMap, so it runs before the catch-all route there.
  await page.route('https://ais.openwaters.io/v1/vessels?*', route => {
    queries.push(new URL(route.request().url()).searchParams.get('q'));
    route.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify({
      type: 'FeatureCollection',
      features: [{ type: 'Feature', id: 224000123, geometry: { type: 'Point', coordinates: [-0.45, 39.42] },
        properties: { mmsi: 224000123, kind: 'vessel', name: 'TEST STAR', type: 70, sog: 0.1, cog: 12, heading: 511, nav_status: 1,
          seen: new Date(Date.now() - 5 * 3600e3).toISOString(), near: 'Valencia' } }],
    }) });
  });
  await page.fill('#q', 'test st');
  const hit = page.locator('#res button', { hasText: 'TEST STAR' });
  await expect(hit).toContainText('224000123 · Valencia · 5 h ago');
  expect(queries).toEqual(['TEST ST']);
  await hit.click();
  await expect(page.locator('#panel')).toBeVisible();
  await expect(page.locator('#pname')).toHaveText('TEST STAR');
  await expect(page.locator('#pdl')).toContainText('39.4200°, -0.4500°');
  // The map moved there: the saved view is centred on the ship.
  const v = await page.evaluate(() => JSON.parse(localStorage.getItem('aisb-view')));
  expect(v.c[0]).toBeCloseTo(39.42, 2); expect(v.c[1]).toBeCloseTo(-0.45, 2);
  expect(errors).toEqual([]);
});

test('search says so when the worldwide lookup fails and offers VesselFinder', async ({ page }) => {
  const { errors } = await openMap(page, { eco: false });
  await page.fill('#q', 'nowhere');
  await expect(page.locator('#res')).toContainText('Worldwide search unavailable');
  await expect(page.locator('#res a')).toHaveAttribute('href', /vesselfinder\.com\/vessels\?name=NOWHERE/);
  expect(errors).toEqual([]);
});

test('a 9-digit MMSI the free feeds miss opens the VesselFinder map on that ship', async ({ page }) => {
  const { errors } = await openMap(page, { eco: false });
  await page.fill('#q', '224000123');
  await page.locator('#res button', { hasText: 'Show MMSI 224000123 on the VesselFinder map' }).click();
  await expect(page.locator('#vf')).toBeVisible();
  await expect(page.locator('#vf')).toHaveAttribute('src', 'vf.html?mmsi=224000123');
  expect(errors).toEqual([]);
});

test('ferries filter: /map?only=pass and tapping the chip show only ferries', async ({ page }) => {
  await page.addInitScript(() => {
    // One ferry (passenger type 60) and one cargo ship (type 70) from the Open Waters stream.
    window.EventSource = class {
      constructor() {
        setTimeout(() => {
          this.onopen && this.onopen();
          const t = Math.floor(Date.now() / 1000);
          for (const f of [
            { type: 'event', mmsi: 261000001, msg_type: 1, lat: 59.8, lon: 22.5, time: t, message: { Sog: 18, Type: 60 } },
            { type: 'event', mmsi: 261000002, msg_type: 1, lat: 59.9, lon: 22.6, time: t, message: { Sog: 11, Type: 70 } },
          ]) this.onmessage && this.onmessage({ data: JSON.stringify(f) });
        }, 0);
      }
      addEventListener() {} close() {}
    };
  });
  const { errors } = await openMap(page, { eco: false });
  // The map script is block-scoped, so count what the "Fleet in view" list shows (both ships are in the default view).
  const title = page.locator('#fleetTitle');
  const shown = async n => expect(title).toHaveText('Fleet in view · ' + n, { timeout: 10_000 });
  const ferryChip = page.locator('#chips .chip', { hasText: 'Ferries' });
  const allChip = page.locator('#chips .chip', { hasText: 'All ships' });

  await shown(2);
  // Tapping "Ferries" while everything shows keeps only ferries; tapping it again shows all ships.
  await ferryChip.click();
  await shown(1);
  await expect(page.locator('#chips .chip[aria-pressed=true]')).toHaveCount(1);
  await ferryChip.click();
  await shown(2);
  await expect(allChip).toHaveAttribute('aria-pressed', 'true');

  // The ferry pages link to /map?only=pass: ferries only, without overwriting the saved choice.
  await page.goto(ORIGIN + '/map.html?only=pass');
  await shown(1);
  await expect(allChip).toHaveAttribute('aria-pressed', 'false');
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('aisb-cats')).cargo)).toBe(true);
  await allChip.click();
  await shown(2);
  expect(errors).toEqual([]);
});
