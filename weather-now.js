/* Baltic AIS: live weather on the Weather page (/weather, /pl/pogoda).
   Fetches current wind, gusts, temperature and waves for a few Baltic sea areas
   from Open-Meteo (free, no key) and shows them as cards. One request to each API. */
(function () {
  'use strict';
  var box = document.getElementById('wxNow');
  if (!box) return;
  var pl = document.documentElement.lang === 'pl';
  // Points are at sea, a few km off each port, so the marine model has wave data.
  var P = [
    ['Zatoka Gdańska', 'Gulf of Gdańsk', 54.55, 18.80],
    ['Hel / Władysławowo', 'Hel / Władysławowo', 54.86, 18.55],
    ['Ustka', 'Ustka', 54.66, 16.85],
    ['Kołobrzeg', 'Kołobrzeg', 54.26, 15.55],
    ['Świnoujście', 'Świnoujście', 54.02, 14.30],
    ['Bornholm', 'Bornholm', 55.30, 14.60],
    ['Gotlandia', 'Gotland', 57.30, 19.10],
    ['Zatoka Ryska', 'Gulf of Riga', 57.40, 23.70],
    ['Zatoka Fińska (Helsinki)', 'Gulf of Finland (Helsinki)', 59.95, 24.90]
  ];
  var lat = P.map(function (p) { return p[2]; }).join(',');
  var lon = P.map(function (p) { return p[3]; }).join(',');
  var q = 'latitude=' + lat + '&longitude=' + lon + '&timezone=auto';
  var T = pl ? {
    load: 'Ładuję pogodę…', fail: 'Nie udało się pobrać pogody. Sprawdź internet i spróbuj ponownie.',
    retry: 'Spróbuj ponownie', wind: 'Wiatr', gust: 'porywy', waves: 'Fale', temp: 'Powietrze',
    upd: 'Dane z Open-Meteo, stan na', map: 'Pokaż na mapie',
    dirs: ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'],
    codes: { 0: 'Bezchmurnie', 1: 'Przeważnie pogodnie', 2: 'Częściowe zachmurzenie', 3: 'Pochmurno', 45: 'Mgła', 48: 'Mgła szronowa',
      51: 'Mżawka', 53: 'Mżawka', 55: 'Gęsta mżawka', 56: 'Marznąca mżawka', 57: 'Marznąca mżawka', 61: 'Słaby deszcz', 63: 'Deszcz', 65: 'Ulewa',
      66: 'Marznący deszcz', 67: 'Marznący deszcz', 71: 'Słaby śnieg', 73: 'Śnieg', 75: 'Intensywny śnieg', 77: 'Ziarnisty śnieg',
      80: 'Przelotny deszcz', 81: 'Przelotny deszcz', 82: 'Silne przelotne opady', 85: 'Przelotny śnieg', 86: 'Silny przelotny śnieg',
      95: 'Burza', 96: 'Burza z gradem', 99: 'Burza z gradem' }
  } : {
    load: 'Loading weather…', fail: 'Could not load the weather. Check your connection and try again.',
    retry: 'Try again', wind: 'Wind', gust: 'gusts', waves: 'Waves', temp: 'Air',
    upd: 'Data from Open-Meteo, as of', map: 'Show on map',
    dirs: ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'],
    codes: { 0: 'Clear sky', 1: 'Mainly clear', 2: 'Partly cloudy', 3: 'Overcast', 45: 'Fog', 48: 'Rime fog',
      51: 'Drizzle', 53: 'Drizzle', 55: 'Dense drizzle', 56: 'Freezing drizzle', 57: 'Freezing drizzle', 61: 'Light rain', 63: 'Rain', 65: 'Heavy rain',
      66: 'Freezing rain', 67: 'Freezing rain', 71: 'Light snow', 73: 'Snow', 75: 'Heavy snow', 77: 'Snow grains',
      80: 'Rain showers', 81: 'Rain showers', 82: 'Violent showers', 85: 'Snow showers', 86: 'Heavy snow showers',
      95: 'Thunderstorm', 96: 'Thunderstorm with hail', 99: 'Thunderstorm with hail' }
  };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function dir(d) { return T.dirs[Math.round(((d % 360) + 360) % 360 / 45) % 8]; }
  function num(v, n) { return v == null || !isFinite(v) ? '–' : Number(v).toFixed(n); }
  function list(j) { return Array.isArray(j) ? j : [j]; }
  function get(u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }); }

  function load() {
    box.setAttribute('aria-busy', 'true');
    box.innerHTML = '<p class="wx-status">' + T.load + '</p>';
    Promise.all([
      get('https://api.open-meteo.com/v1/forecast?' + q + '&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m&wind_speed_unit=kn'),
      get('https://marine-api.open-meteo.com/v1/marine?' + q + '&current=wave_height,wave_direction,wave_period').catch(function () { return null; })
    ]).then(function (res) {
      var met = list(res[0]), sea = res[1] ? list(res[1]) : [];
      var when = '';
      var html = P.map(function (p, i) {
        var c = (met[i] && met[i].current) || {}, s = (sea[i] && sea[i].current) || {};
        if (!when && c.time) when = c.time;
        var ws = c.wind_speed_10m, wd = c.wind_direction_10m;
        var arrow = wd == null ? '' : '<span class="wx-arrow" style="transform:rotate(' + (wd + 180) + 'deg)" aria-hidden="true">↑</span>';
        var name = pl ? p[0] : p[1];
        return '<article class="wx-card"><h3>' + esc(name) + '</h3>' +
          '<p class="wx-sky">' + esc(T.codes[c.weather_code] || '') + '</p>' +
          '<p class="wx-wind">' + arrow + '<strong>' + num(ws, 0) + ' kn</strong> ' + (wd == null ? '' : dir(wd)) + '</p>' +
          '<dl><div><dt>' + T.gust + '</dt><dd>' + num(c.wind_gusts_10m, 0) + ' kn</dd></div>' +
          '<div><dt>' + T.waves + '</dt><dd>' + num(s.wave_height, 1) + ' m</dd></div>' +
          '<div><dt>' + T.temp + '</dt><dd>' + num(c.temperature_2m, 0) + ' °C</dd></div></dl>' +
          '<a class="text-link" href="/map?lat=' + p[2] + '&amp;lon=' + p[3] + '&amp;z=9&amp;layer=wind">' + T.map + ' <span aria-hidden="true">→</span></a></article>';
      }).join('');
      box.innerHTML = '<div class="wx-grid">' + html + '</div>' +
        (when ? '<p class="wx-updated">' + T.upd + ' ' + esc(when.replace('T', ' ')) + '</p>' : '');
      box.removeAttribute('aria-busy');
    }).catch(function (e) {
      console.warn('weather', e);
      box.innerHTML = '<p class="wx-status">' + T.fail + '</p><button type="button" class="button secondary" id="wxRetry">' + T.retry + '</button>';
      box.removeAttribute('aria-busy');
      document.getElementById('wxRetry').onclick = load;
    });
  }
  load();
})();
