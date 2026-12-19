// The Weather page (/weather, /pl/pogoda) shows current weather from Open-Meteo,
// and its buttons open the map with the weather layer already on.
// Open-Meteo is mocked; every other external request is aborted.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const ORIGIN = 'http://ais.test';
const LEAFLET = path.dirname(require.resolve('leaflet/dist/leaflet.js'));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json' };

async function serve(page, { meteo = 'ok' } = {}) {
  const errors = [];
  const meteoCalls = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === ORIGIN) {
      const file = path.join(ROOT, decodeURIComponent(url.pathname));
      if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404 });
      return route.fulfill({ body: fs.readFileSync(file), contentType: TYPES[path.extname(file)] || 'application/octet-stream' });
    }
    if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\/1\.9\.4\/leaflet\.min\.(js|css)$/.test(url.pathname)) {
      return route.fulfill({ path: path.join(LEAFLET, url.pathname.endsWith('.js') ? 'leaflet.js' : 'leaflet.css') });
    }
    if (url.hostname.endsWith('open-meteo.com')) {
      meteoCalls.push(url.href);
      if (meteo === 'fail') return route.fulfill({ status: 500, body: '' });
      const n = (url.searchParams.get('latitude') || '').split(',').length;
      const marine = url.hostname.startsWith('marine');
      const cur = (i) => marine ? { time: '2026-12-19T16:00', wave_height: 1.2 + i / 10, wave_direction: 250, wave_period: 5 }
        : { time: '2026-12-19T16:00', temperature_2m: 3.4, weather_code: 3, wind_speed_10m: 14 + i, wind_direction_10m: 225, wind_gusts_10m: 22 + i };
      const body = Array.from({ length: n }, (_, i) => ({ current: cur(i) }));
      return route.fulfill({ contentType: 'application/json', body: JSON.stringify(n === 1 ? body[0] : body) });
    }
    return route.abort();
  });
  await page.addInitScript(() => {
    window.WebSocket = class { constructor() { setTimeout(() => this.onclose && this.onclose(), 0); } send() {} close() {} };
  });
  return { errors, meteoCalls };
}

test('Polish weather page shows the current weather', async ({ page }) => {
  const { errors } = await serve(page);
  await page.goto(ORIGIN + '/pl/pogoda.html');
  const cards = page.locator('#wxNow .wx-card');
  await expect(cards).toHaveCount(9);
  await expect(cards.first()).toContainText('Zatoka Gdańska');
  await expect(cards.first()).toContainText('14 kn SW');
  await expect(cards.first()).toContainText('porywy22 kn');
  await expect(cards.first()).toContainText('1.2 m');
  await expect(cards.first()).toContainText('Pochmurno');
  await expect(page.locator('.wx-updated')).toContainText('2026-12-19 16:00');
  expect(errors).toEqual([]);
});

test('English weather page shows the current weather', async ({ page }) => {
  await serve(page);
  await page.goto(ORIGIN + '/weather.html');
  await expect(page.locator('#wxNow .wx-card')).toHaveCount(9);
  await expect(page.locator('#wxNow .wx-card').first()).toContainText('Gulf of Gdańsk');
  await expect(page.locator('#wxNow .wx-card').first()).toContainText('Overcast');
});

test('weather page says so when the weather cannot be loaded, and can retry', async ({ page }) => {
  const { meteoCalls } = await serve(page, { meteo: 'fail' });
  await page.goto(ORIGIN + '/pl/pogoda.html');
  await expect(page.locator('#wxNow')).toContainText('Nie udało się pobrać pogody');
  const before = meteoCalls.length;
  await page.locator('#wxRetry').click();
  await expect.poll(() => meteoCalls.length).toBeGreaterThan(before);
});

for (const [layer, button] of [['wind', '#mtb'], ['radar', '#wxb']]) {
  test(`/map?layer=${layer} opens the map with that weather layer on`, async ({ page }) => {
    const { errors } = await serve(page);
    await page.addInitScript(() => localStorage.setItem('aisb-eco', '0'));
    await page.goto(ORIGIN + '/map.html?layer=' + layer);
    await expect(page.locator(button)).toHaveAttribute('aria-pressed', 'true');
    expect(errors).toEqual([]);
  });
}
