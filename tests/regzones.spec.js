// Regulatory zones and route planner (regzones.js): layers load from data/regzones,
// the planner reports zones, load lines and warnings, and AIS still starts cleanly.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const ORIGIN = 'http://ais.test';
const LEAFLET = path.dirname(require.resolve('leaflet/dist/leaflet.js'));
const TYPES = { '.json': 'application/json', '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.geojson': 'application/geo+json' };

async function open(page, query = '?rz=1', lang = 'en') {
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
  await page.addInitScript(lang => {
    localStorage.setItem('aisb-eco', '0');
    localStorage.setItem('aisb-lang', lang);
    localStorage.setItem('aisb-view', JSON.stringify({ c: [57, 12], z: 5 }));
    window.WebSocket = class { constructor() { setTimeout(() => this.onclose && this.onclose(), 0); } send() {} close() {} };
  }, lang);
  await page.goto(ORIGIN + '/map.html' + query);
  return errors;
}


const EN = ['A · MARPOL: emission', 'B · MARPOL: special', 'C · Load lines', 'D · Ballast water', 'E · Garbage'];
const PL = ['A · MARPOL: obszary kontroli', 'B · MARPOL: obszary specjalne', 'C · Linie ładunkowe', 'D · Wody balastowe', 'E · Odpady'];
async function allOn(page, names) { for (const n of names) await page.locator('#rz').getByLabel(n).check(); }
async function clickAt(page, ll) {
  const pt = await page.evaluate(ll => { const p = AISB.map.latLngToContainerPoint(ll); return { x: p.x, y: p.y }; }, ll);
  const box = await page.locator('#map').boundingBox();
  await page.mouse.click(box.x + pt.x, box.y + pt.y);
}

test('zones panel (EN): layers, annex filter, legend, disclaimer and popup', async ({ page }) => {
  const errors = await open(page);
  const pane = page.locator('#rz');
  await expect(pane).toBeVisible();
  await expect(pane).toContainText('does not replace official charts');
  await allOn(page, EN);
  await expect.poll(() => pane.locator('.rz-legend li').count()).toBeGreaterThan(30);   // Stage 1 + Europe + world special areas
  await expect(pane.locator('.rz-layers')).toContainText('Antarctic area – Annex II special area');
  await expect(pane.getByLabel('Annex II')).toBeEnabled();
  await expect.poll(() => page.locator('.leaflet-rz-pane path').count()).toBeGreaterThan(10);
  await clickAt(page, [56.5, 18.5]);           // Baltic Proper, far from ships
  const pop = page.locator('.rz-popup');
  await expect(pop).toContainText('Baltic Sea ECA');
  await expect(pop).toContainText('Annex IV special area');
  await expect(pop).toContainText('Baltic Sea (bounded by the parallel of the Skaw)');
  await expect(pop).toContainText('exchange not possible');
  await expect(pop).toContainText('Garbage at this location');
  await expect(pop.locator('tr', { hasText: 'Food waste, comminuted' })).toContainText('yes');
  await expect(pop.locator('tr', { hasText: 'Food waste, not comminuted' })).toContainText('no');
  // Annex filter hides Annex IV
  await page.keyboard.press('Escape');
  await page.locator('#rz').getByLabel('Annex IV').uncheck();
  await expect(pane.locator('.rz-legend li.off')).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('zone lookup matches the regulation boundaries', async ({ page }) => {
  await open(page);
  await page.evaluate(() => RZ.ready.then(() => RZ.load([-20, 46, 31, 68])));
  const at = (lat, lon) => page.evaluate(([a, b]) => RZ.zonesAt(a, b), [lat, lon]);
  expect(await at(55.0, 16.0)).toEqual(expect.arrayContaining(['eca-baltic', 'sa-baltic-1', 'sa-baltic-4', 'sa-baltic-5', 'll-baltic', 'bwm-baltic-no', 'garb-12-100']));
  expect(await at(57.5, 11.5)).toContain('eca-baltic');                 // Kattegat, south of the Skaw parallel
  expect(await at(58.0, 10.0)).toEqual(expect.arrayContaining(['eca-north-sea', 'sa-north-sea-5', 'll-zone2']));
  expect(await at(58.0, 10.0)).not.toContain('eca-baltic');
  expect(await at(50.0, -5.5)).not.toContain('eca-north-sea');          // west of 5°W
  expect(await at(50.0, -5.5)).toContain('sa-nwew-1');
  expect(await at(61.0, -2.0)).toContain('ll-zone1');
  expect(await at(61.0, 2.0)).toContain('ll-zone2');
  expect(await at(55.0, -17.0)).toContain('ll-zone1');                  // west of 15°W from 45°N is Zone I
  expect(await at(66.5, -5.0)).toEqual(expect.arrayContaining(['bwm-b41-200', 'garb-100']));
});

test('garbage rules follow Annex V (outside / inside special areas)', async ({ page }) => {
  await open(page);
  await page.evaluate(() => RZ.ready.then(() => RZ.load([-20, 46, 31, 68])));
  const g = (band, sa) => page.evaluate(([b, s]) => Object.fromEntries(RZ.garbageAt(b, s)), [band, sa]);
  expect(await g(0, false)).toMatchObject({ food_comminuted: 'no', food_whole: 'no', other: 'no', clean_hold: 'yes' });
  expect(await g(3, false)).toMatchObject({ food_comminuted: 'yes', food_whole: 'no', cargo_dry: 'no' });
  expect(await g(12, false)).toMatchObject({ food_whole: 'yes', cargo_dry: 'yes', carcass: 'cond', other: 'no' });
  expect(await g(100, false)).toMatchObject({ carcass: 'yes' });
  expect(await g(3, true)).toMatchObject({ food_comminuted: 'no' });
  expect(await g(12, true)).toMatchObject({ food_comminuted: 'yes', food_whole: 'no', cargo_dry: 'no', cargo_wash: 'cond', clean_hold: 'cond', carcass: 'no', other: 'no' });
});

test('load line season by date and ship length', async ({ page }) => {
  await open(page);
  const line = (id, date, len) => page.evaluate(async ([id, date, len]) => {
    const f = await (await fetch('data/regzones/stage1/loadlines.geojson')).json();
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

for (const [lang, names, expectText] of [
  ['en', EN, ['NM', 'Baltic Sea ECA', 'North Sea ECA', 'Fuel ≤0.10% S required', 'Winter (W) load line applies', 'not possible / not recommended', 'Garbage – allowed:']],
  ['pl', PL, ['Mm', 'ECA Morza Bałtyckiego', 'ECA Morza Północnego', 'Wymagane paliwo ≤0,10% S', 'Obowiązuje linia zimowa (W)', 'niemożliwa / niezalecana', 'Odpady – wolno:']]]) {
  test(`route planner (${lang}): Gdańsk → Skagerrak summary and warnings`, async ({ page }) => {
    const errors = await open(page, '?rz=1', lang);
    await allOn(page, names);
    const dep = page.locator('#rz input[type=datetime-local]');
    await dep.fill('2026-12-20T08:00'); await dep.dispatchEvent('change');
    await page.evaluate(() => RZ.setPoints([[54.6, 18.8], [55.3, 14.6], [57.2, 11.6], [58.0, 10.3], [58.2, 7.0]]));
    const sum = page.locator('#rz .rz-sum');
    for (const s of expectText) await expect(sum).toContainText(s);
    const r = await page.evaluate(() => RZ.analyse().total);
    expect(r).toBeGreaterThan(400); expect(r).toBeLessThan(500);
    expect(errors).toEqual([]);
  });
}

test('language switch PL/EN changes the map labels and remembers the choice', async ({ page }) => {
  const errors = await open(page, '?rz=1', 'en');
  await expect(page.locator('#rzb')).toHaveText('Zones & route');
  await expect(page.locator('#wxb')).toHaveText('Precipitation radar');
  await page.locator('#langToggle').click();
  await expect(page.locator('#rzb')).toHaveText('Strefy i trasa');
  await expect(page.locator('#wxb')).toHaveText('Radar opadów');
  await expect(page.locator('#rz')).toContainText('nie zastępuje oficjalnych map');
  await expect(page.locator('#note')).toContainText('Tylko informacyjnie');
  await expect(page.locator('html')).toHaveAttribute('lang', 'pl');
  expect(await page.evaluate(() => localStorage.getItem('aisb-lang'))).toBe('pl');
  expect(errors).toEqual([]);
});

test('drawing a route by clicking the map', async ({ page }) => {
  await open(page);
  await page.locator('#rz button', { hasText: 'Draw route' }).click();
  for (const ll of [[55.5, 16.0], [56.5, 19.0]]) await clickAt(page, ll);
  await expect(page.locator('.rz-pt')).toHaveCount(2);
  await expect(page.locator('#rz .rz-sum')).toContainText('Distance');
});

test('Stage 2 (Europe) and Stage 3 (world) areas', async ({ page }) => {
  const errors = await open(page);
  const at = async (lat, lon) => { await page.evaluate(([a, b]) => RZ.ready.then(() => RZ.loadAt(a, b)), [lat, lon]);
    return page.evaluate(([a, b]) => RZ.zonesAt(a, b), [lat, lon]); };
  expect(await at(35.0, 18.0)).toEqual(expect.arrayContaining(['eca-mediterranean', 'sa-med-1', 'sa-med-5', 'll-med', 'garb-100']));
  expect(await at(42.8, 4.0)).toEqual(expect.arrayContaining(['eca-mediterranean', 'll-med-winter']));
  expect(await at(42.8, 4.0)).not.toContain('ll-med');
  expect(await at(40.8, 28.0)).toEqual(expect.arrayContaining(['sa-med-1', 'll-med']));     // Sea of Marmara: Med special area …
  expect(await at(40.8, 28.0)).not.toContain('eca-mediterranean');                          // … but east of the Çanakkale line
  expect(await at(36.0, -6.3)).not.toContain('eca-mediterranean');                          // west of Trafalgar–Spartel
  expect(await at(36.0, -6.3)).toContain('ll-summer-atl');
  expect(await at(43.0, 34.0)).toEqual(expect.arrayContaining(['sa-black-1', 'sa-black-5', 'll-black']));
  expect(await at(46.0, 36.5)).toContain('ll-black-winter');
  expect(await at(45.5, -5.0)).toContain('ll-zone2');
  expect(await at(40.0, -20.0)).toContain('ll-zone2-wna');
  expect(await at(28.5, -16.0)).toContain('ll-tropical');
  expect(await at(20.0, 38.0)).toEqual(expect.arrayContaining(['sa-red-1', 'sa-red-5']));
  expect(await at(12.5, 48.0)).toContain('sa-aden-1');
  expect(await at(26.5, 52.0)).toEqual(expect.arrayContaining(['sa-gulfs-1', 'sa-gulfs-5']));
  expect(await at(18.8, 59.4)).toContain('sa-oman-1');
  expect(await at(-35.0, 19.0)).toContain('sa-safr-1');
  expect(await at(-65.0, 0.0)).toEqual(expect.arrayContaining(['sa-antarctic-1', 'sa-antarctic-2', 'sa-antarctic-5']));
  expect(await at(15.0, -75.0)).toContain('sa-caribbean-5');
  expect(await at(10.0, -85.0)).not.toContain('sa-caribbean-5');                           // Pacific side of Central America
  expect(await at(32.3, -64.8)).not.toContain('sa-caribbean-5');                           // Bermuda, outside 30°N
  expect(await at(30.5, -40.0)).toEqual(expect.arrayContaining(['bwm-b41-200', 'garb-100']));   // world tiles
  // ECAs from Annex VI Appendix VII coordinates
  expect(await at(67.0, 10.0)).toContain('eca-norwegian-sea');
  expect(await at(75.0, 10.0)).not.toContain('eca-norwegian-sea');                         // north of the outer limit
  expect(await at(53.0, -10.0)).toContain('eca-ne-atlantic');                              // west of Ireland
  expect(await at(46.0, -6.5)).toContain('eca-ne-atlantic');                               // Bay of Biscay
  expect(await at(49.5, -4.0)).not.toContain('eca-ne-atlantic');                           // English Channel = North Sea ECA
  expect(await at(45.0, -25.0)).not.toContain('eca-ne-atlantic');                          // high seas
  expect(await at(35.0, -74.0)).toContain('eca-na-atlantic');
  expect(await at(27.0, -90.0)).toContain('eca-na-atlantic');                              // Gulf of Mexico
  expect(await at(40.0, -125.0)).toContain('eca-na-pacific');
  expect(await at(40.0, -135.0)).not.toContain('eca-na-pacific');                          // beyond 200 NM
  expect(await at(21.0, -157.0)).toContain('eca-na-hawaii');
  expect(await at(18.0, -66.5)).toContain('eca-us-caribbean');
  expect(await at(60.0, -85.0)).toContain('eca-canadian-arctic');                          // Hudson Bay
  expect(await at(60.0, -85.0)).not.toContain('eca-na-atlantic');
  expect(errors).toEqual([]);
});

test('Europe load line seasons (Mediterranean, Black Sea, tropical, WNA)', async ({ page }) => {
  await open(page);
  const line = (id, date, len) => page.evaluate(async ([id, date, len]) => {
    const f = await (await fetch('data/regzones/stage2/loadlines.geojson')).json();
    return RZ.seasonLine(f.features.find(x => x.properties.id === id).properties, Date.parse(date), len); }, [id, date, len]);
  expect(await line('ll-med-winter', '2026-12-20', 'le100')).toBe('W');
  expect(await line('ll-med-winter', '2026-12-20', 'gt100')).toBe('S');
  expect(await line('ll-med-winter', '2026-03-16', 'le100')).toBe('S');
  expect(await line('ll-black-winter', '2027-02-28', 'le100')).toBe('W');
  expect(await line('ll-black-winter', '2027-03-01', 'le100')).toBe('S');
  expect(await line('ll-tropical', '2026-07-01', 'gt100')).toBe('T');
  expect(await line('ll-zone2-wna', '2026-12-01', 'le100')).toBe('WNA');
  expect(await line('ll-zone2-wna', '2026-12-01', 'gt100')).toBe('W');
});

test('route planner: Lisbon → Piraeus and on across the Atlantic', async ({ page }) => {
  const errors = await open(page, '?rz=1', 'en');
  await allOn(page, EN);
  const dep = page.locator('#rz input[type=datetime-local]');
  await dep.fill('2026-12-20T08:00'); await dep.dispatchEvent('change');
  await page.evaluate(() => RZ.setPoints([[38.6, -9.5], [36.0, -6.5], [35.95, -5.3], [37.3, 0.0], [37.4, 11.5], [35.8, 15.0], [36.3, 22.0]]));
  const sum = page.locator('#rz .rz-sum');
  for (const s of ['Mediterranean Sea ECA (SOx, PM)', 'Entering: Mediterranean Sea – Annex V special area', 'Summer (S) load line applies', 'Garbage – allowed:'])
    await expect(sum).toContainText(s);
  expect(await page.evaluate(() => RZ.analyse().legs.every(l => !l.garbNoData))).toBe(true);
  await page.evaluate(() => RZ.setPoints([[36.0, -6.5], [30.0, -40.0], [18.5, -66.0], [16.0, -75.0]]));
  for (const s of ['Wider Caribbean region – Annex V special area', '≥200 NM from land']) await expect(sum).toContainText(s);
  const r = await page.evaluate(() => RZ.analyse());
  expect(r.total).toBeGreaterThan(3500);
  expect(r.legs.every(l => !l.garbNoData)).toBe(true);                 // world tiles cover the whole route
  expect(errors).toEqual([]);
});
