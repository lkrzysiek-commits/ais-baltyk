/* Simple PL/EN translations for the map page. Strings live in i18n/pl.json and i18n/en.json.
 * Language: saved choice (localStorage aisb-lang, shared with the portal), else the browser language.
 * Translates only static labels of map.html; texts set by the AIS code itself stay as they are. */
(() => {
'use strict';
const KEY = 'aisb-lang', dicts = {};
let lang = null;
try { lang = localStorage.getItem(KEY); } catch (e) {}
if (lang !== 'pl' && lang !== 'en') lang = /^pl\b/i.test(navigator.language || '') ? 'pl' : 'en';
const load = l => dicts[l] ? Promise.resolve(dicts[l]) : fetch('i18n/' + l + '.json').then(r => { if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); }).then(d => (dicts[l] = d));
function t(k, v) { const d = dicts[lang] || {}; let s = d[k]; if (s == null) s = (dicts.en || {})[k]; if (s == null) return k;
  return v ? s.replace(/\{(\w+)\}/g, (m, n) => v[n] != null ? v[n] : m) : s; }
let btn = null, noteText = null;
function apply() {
  const d = dicts[lang]; if (!d) return;
  document.documentElement.lang = lang;
  for (const [sel, attrs] of Object.entries(d.static || {})) { const el = document.querySelector(sel); if (!el) continue;
    for (const [a, v] of Object.entries(attrs)) { if (a === 'text') el.textContent = v; else el.setAttribute(a, v); } }
  const note = document.getElementById('note');
  if (note) { if (!noteText) noteText = [...note.childNodes].find(n => n.nodeType === 3 && /\S/.test(n.data));
    if (noteText) noteText.data = noteText.data.replace(/^[^·]*/, d.note_prefix + ' '); }
  if (!btn) { btn = document.createElement('button'); btn.className = 'home-link'; btn.id = 'langToggle';
    btn.onclick = () => set(lang === 'pl' ? 'en' : 'pl');
    const night = document.getElementById('nightToggle'); if (night) night.after(btn); else document.body.prepend(btn); }
  btn.textContent = d.lang_switch; btn.setAttribute('aria-label', d.lang_switch_aria); btn.title = d.lang_switch_aria; }
function set(l) { if (l !== 'pl' && l !== 'en') return Promise.resolve();
  return Promise.all([load(l), load('en')]).then(() => { lang = l; try { localStorage.setItem(KEY, l); } catch (e) {}
    apply(); document.dispatchEvent(new CustomEvent('aisb:lang', { detail: l })); }); }
const ready = Promise.all([load(lang), load('en')]).then(apply).catch(e => console.warn('i18n', e));
window.I18N = { t, set, ready, get lang() { return lang; }, get locale() { return lang === 'pl' ? 'pl-PL' : 'en-GB'; } };
})();
