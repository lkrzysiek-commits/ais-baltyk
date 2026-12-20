// Regulatory zones and route planner (regzones.js): layers load from data/regzones,
// the planner reports zones, load lines and warnings, and AIS still starts cleanly.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const ORIGIN = 'http://ais.test';
const LEAFLET = path.dirname(require.resolve('leaflet/dist/leaflet.js'));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.geojson': 'application/geo+json' };

async function open(page, query = '?rz=1') {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === ORIGIN) {
      const file = path.join(ROOT, decodeURIComponent(url.pathname));
      if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404 });
      return route.fulfill({ body: fs.readFileSync(file), contentType: TYPES[path.extname(file)] || 'application/octet-stream' });
    }
    if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\/1\.9\.4\/leaflet\.min\.(js|css)$/.test(url.pathname))
      return route.fulfill({ path: path.join(LEAFLET, url.pathname.endsWith('.js') ? 'leaflet.js' : 'leaflet.css') });
    return route.abort();
  });
  await page.addInitScript(() => {
    localStorage.setItem('aisb-eco', '0');
    localStorage.setItem('aisb-view', JSON.stringify({ c: [57, 12], z: 5 }));
    window.WebSocket = class { constructor() { setTimeout(() => this.onclose && this.onclose(), 0); } send() {} close() {} };
  });
  await page.goto(ORIGIN + '/map.html' + query);
  return errors;
}

test('zones panel: layers, legend, disclaimer and popup', async ({ page }) => {
  const errors = await open(page);
  const pane = page.locator('#rz');
  await expect(pane).toBeVisible();
  await expect(pane).toContainText('nie zastępuje oficjalnych map');
  for (const name of ['A · MARPOL', 'B · Linie ładunkowe', 'C · Wody balastowe']) await pane.getByLabel(name).check();
  await expect(pane.locator('.rz-legend li')).toHaveCount(9);
  await expect.poll(() => page.locator('.leaflet-rz-pane path').count()).toBeGreaterThan(5);
  // Click in the Baltic Proper (no ship there): popup lists all three regimes.
  const pt = await page.evaluate(() => { const p = AISB.map.latLngToContainerPoint([56.5, 18.5]); return { x: p.x, y: p.y }; });
  const box = await page.locator('#map').boundingBox();
  await page.mouse.click(box.x + pt.x, box.y + pt.y);
  const pop = page.locator('.rz-popup');
  await expect(pop).toContainText('Obszar Morza Bałtyckiego');
  await expect(pop).toContainText('Morze Bałtyckie (do równoleżnika Skaw)');
  await expect(pop).toContainText('wymiana niemożliwa');
  await expect(pop).toContainText('Podstawa prawna');
  expect(errors).toEqual([]);
});

test('zone lookup matches the regulation boundaries', async ({ page }) => {
  await open(page);
  await page.evaluate(() => RZ.load());
  const at = (lat, lon) => page.evaluate(([a, b]) => RZ.zonesAt(a, b), [lat, lon]);
  expect(await at(55.0, 16.0)).toEqual(expect.arrayContaining(['baltic-sea-area', 'll-baltic', 'bwm-baltic-no']));
  expect(await at(57.5, 11.5)).toContain('baltic-sea-area');            // Kattegat, south of the Skaw parallel
  expect(await at(58.0, 10.0)).toEqual(expect.arrayContaining(['north-sea-area', 'll-zone2']));   // Skagerrak
  expect(await at(58.0, 10.0)).not.toContain('baltic-sea-area');
  expect(await at(50.0, -5.5)).not.toContain('north-sea-area');          // west of 5°W
  expect(await at(50.0, -5.5)).toContain('nw-european-waters');
  expect(await at(61.0, -2.0)).toContain('ll-zone1');                    // west of Greenwich, north of 60°N
  expect(await at(61.0, 2.0)).toContain('ll-zone2');
  expect(await at(66.5, -5.0)).toContain('bwm-b41-200');                 // Norwegian Sea, far from land
});

test('load line season by date and ship length', async ({ page }) => {
  await open(page);
  const line = (id, date, len) => page.evaluate(async ([id, date, len]) => {
    await RZ.load(); const f = await (await fetch('data/regzones/loadlines.geojson')).json();
    return RZ.seasonLine(f.features.find(x => x.properties.id === id).properties, Date.parse(date), len); }, [id, date, len]);
  expect(await line('ll-baltic', '2026-12-20', 'gt100')).toBe('S');
  expect(await line('ll-baltic', '2026-12-20', 'le100')).toBe('W');
  expect(await line('ll-baltic', '2026-04-01', 'le100')).toBe('S');
  expect(await line('ll-zone2', '2026-03-31', 'gt100')).toBe('W');
  expect(await line('ll-zone2', '2026-11-01', 'gt100')).toBe('W');
  expect(await line('ll-zone2', '2026-10-31', 'gt100')).toBe('S');
  expect(await line('ll-zone1', '2026-10-16', 'le100')).toBe('WNA');
  expect(await line('ll-zone1', '2026-04-16', 'gt100')).toBe('S');
});

test('route planner: Gdańsk → Skagerrak summary and warnings', async ({ page }) => {
  const errors = await open(page);
  for (const name of ['A · MARPOL', 'B · Linie ładunkowe', 'C · Wody balastowe']) await page.locator('#rz').getByLabel(name).check();
  await page.locator('#rz input[type=datetime-local]').fill('2026-12-20T08:00');
  await page.locator('#rz input[type=datetime-local]').dispatchEvent('change');
  await page.evaluate(() => RZ.setPoints([[54.6, 18.8], [55.3, 14.6], [57.2, 11.6], [58.0, 10.3], [58.2, 7.0]]));
  const sum = page.locator('#rz .rz-sum');
  await expect(sum).toContainText('Mm');
  await expect(sum).toContainText('Obszar Morza Bałtyckiego');
  await expect(sum).toContainText('Obszar Morza Północnego');
  await expect(sum).toContainText('Wymagane paliwo ≤0,10% S');
  await expect(sum).toContainText('Obowiązuje linia zimowa (W)');        // Zone II in December
  await expect(sum).toContainText('Niemożliwa / niezalecana');
  const r = await page.evaluate(() => { const a = RZ.analyse(); return { total: a.total, events: a.events.length }; });
  expect(r.total).toBeGreaterThan(400);
  expect(r.total).toBeLessThan(500);
  expect(errors).toEqual([]);
});

test('drawing a route by clicking the map', async ({ page }) => {
  await open(page);
  await page.locator('#rz button', { hasText: 'Rysuj trasę' }).click();
  const box = await page.locator('#map').boundingBox();
  for (const ll of [[55.5, 16.0], [56.5, 19.0]]) {
    const pt = await page.evaluate(ll => { const p = AISB.map.latLngToContainerPoint(ll); return { x: p.x, y: p.y }; }, ll);
    await page.mouse.click(box.x + pt.x, box.y + pt.y);
  }
  await expect(page.locator('.rz-pt')).toHaveCount(2);
  await expect(page.locator('#rz .rz-sum')).toContainText('Dystans');
});
