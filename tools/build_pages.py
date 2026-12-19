#!/usr/bin/env python3
"""Builds the static portal pages in English and Polish.

Run from the repository root:  python3 tools/build_pages.py
It rewrites the portal HTML files, the port pages and sitemap.xml.
map.html, vf.html and offline.html are not touched.

To move the site to your own domain later, change BASE below and run the
script again: every canonical link, hreflang link and the sitemap follow it.
"""
import datetime
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from ports_data import PORTS  # noqa: E402

BASE = "https://ais-baltyk.l-krzysiek.workers.dev"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
GITHUB = "https://github.com/lkrzysiek-commits/ais-baltyk"

T = {
    "en": dict(
        brand_tag="Free ship tracking for the Baltic Sea.",
        skip="Skip to content", menu="Main navigation",
        night="Switch to night mode", switch="Polski", switch_label="Ta strona po polsku",
        nav=[("home", "/", "Home"), ("map", "/map", "AIS map"), ("ports", "/ports", "Ports"),
             ("weather", "/weather", "Weather"), ("ice", "/ice", "Ice"), ("about", "/about", "About")],
        foot_sources="Data sources &amp; limitations", foot_gh="GitHub project",
        foot_data='AIS data: <a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic</a> (CC BY 4.0), '
                  '<a href="https://openwaters.io/ais/">Open Waters AIS</a> (ODbL) and '
                  '<a href="https://www.vesselfinder.com/">VesselFinder</a>.',
        disclaimer="For informational use only. Not for navigation.",
        crumbs="Breadcrumb",
    ),
    "pl": dict(
        brand_tag="Darmowa mapa statków na Bałtyku.",
        skip="Przejdź do treści", menu="Menu główne",
        night="Włącz tryb nocny", switch="English", switch_label="This page in English",
        nav=[("home", "/pl/", "Start"), ("map", "/map", "Mapa AIS"), ("ports", "/pl/porty", "Porty"),
             ("weather", "/pl/pogoda", "Pogoda"), ("ice", "/pl/lod", "Lód"), ("about", "/pl/o-projekcie", "O projekcie")],
        foot_sources="Źródła danych i ograniczenia", foot_gh="Projekt na GitHubie",
        foot_data='Dane AIS: <a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic</a> (CC BY 4.0), '
                  '<a href="https://openwaters.io/ais/">Open Waters AIS</a> (ODbL) i '
                  '<a href="https://www.vesselfinder.com/">VesselFinder</a>.',
        disclaimer="Tylko do celów informacyjnych. Nie do nawigacji.",
        crumbs="Ścieżka",
    ),
}

PAGES = []  # (lang, path) for the sitemap, with alternates


def e(s):
    return html.escape(s, quote=True)


def maplink(lat, lon, z=11):
    return f"/map?lat={lat:.2f}&amp;lon={lon:.2f}&amp;z={z}"


def page(*, lang, path, alt, title, desc, current, body, jsonld=(), og_type="website"):
    """Writes one page. path and alt are URL paths ('/pl/porty'); alt is the other language."""
    t = T[lang]
    other = "pl" if lang == "en" else "en"
    url = BASE + path
    en_path, pl_path = (path, alt) if lang == "en" else (alt, path)
    nav = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if key == current else ""}>{label}</a>'
        for key, href, label in t["nav"])
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>\n' for j in jsonld)
    doc = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{BASE}{en_path}">
<link rel="alternate" hreflang="pl" href="{BASE}{pl_path}">
<link rel="alternate" hreflang="x-default" href="{BASE}{en_path}">
<meta name="theme-color" content="#faf8f5">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Baltic AIS">
<meta property="og:locale" content="{'pl_PL' if lang == 'pl' else 'en_GB'}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="stylesheet" href="/portal.css">
<script src="/theme.js"></script>
{ld}</head>
<body>
<a href="#content" class="skip">{t['skip']}</a>
<header class="site-header"><div class="wrap header-inner"><a class="brand" href="{t['nav'][0][1]}"><img src="/icon.svg" width="34" height="34" alt="">Baltic AIS</a><nav aria-label="{t['menu']}">{nav}</nav><div class="header-tools"><a class="lang-switch" href="{alt}" hreflang="{other}" lang="{other}" aria-label="{t['switch_label']}"><span aria-hidden="true">{other.upper()}</span></a><button id="themeToggle" class="theme-toggle" type="button" aria-label="{t['night']}">☾</button></div></div></header>
<main id="content">{body}</main>
<footer><div class="wrap footer-inner"><div><strong>Baltic AIS</strong><p>{t['brand_tag']}</p></div><div><a href="{t['nav'][5][1]}">{t['foot_sources']}</a><a href="{GITHUB}">{t['foot_gh']}</a><a href="{alt}" hreflang="{other}" lang="{other}">{t['switch']}</a></div><p class="footer-data">{t['foot_data']}</p><p class="disclaimer">{t['disclaimer']}</p></div></footer>
</body>
</html>
"""
    rel = path.strip("/")
    if rel == "":
        file = "index.html"
    elif path.endswith("/"):
        file = rel + "/index.html"
    else:
        file = rel + ".html"
    full = os.path.join(ROOT, file)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(doc)
    PAGES.append((path, en_path, pl_path))


def crumbs(lang, items):
    """items: list of (label, path); the last one is the current page."""
    t = T[lang]
    parts = []
    for i, (label, href) in enumerate(items):
        if i == len(items) - 1:
            parts.append(f'<li aria-current="page">{label}</li>')
        else:
            parts.append(f'<li><a href="{href}">{label}</a></li>')
    html_ = f'<nav class="crumbs" aria-label="{t["crumbs"]}"><ol>{"".join(parts)}</ol></nav>'
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": html.unescape(label), "item": BASE + href}
        for i, (label, href) in enumerate(items)]}
    return html_, ld


def faq_ld(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas]}


def faq_html(qas):
    return "".join(f"<details class=\"faq\"><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in qas)


def slug_en(p):
    return p.get("slug_en", p["slug"])


def port_cards(lang):
    out = []
    for p in PORTS:
        if lang == "pl":
            out.append(f'<li><a href="/pl/porty/{p["slug"]}">{p["name_pl"]}</a> <span>{p["country_pl"]}</span></li>')
        else:
            out.append(f'<li><a href="/ports/{slug_en(p)}">{p["name_en"]}</a> <span>{p["country_en"]}</span></li>')
    return f'<ul class="port-list">{"".join(out)}</ul>'


WEBSITE_LD = {"@context": "https://schema.org", "@type": "WebSite", "name": "Baltic AIS", "url": BASE + "/",
              "inLanguage": ["en", "pl"],
              "description": "Free AIS ship tracking, marine weather and ice information for the Baltic Sea."}


# ---------------------------------------------------------------- home pages
def home_en():
    qas = [
        ("Is Baltic AIS free?", "Yes. The map and all pages are free and need no account."),
        ("Where does the ship data come from?", "From Fintraffic Digitraffic (strongest in the northern Baltic), the Open Waters AIS stream (the rest of the Baltic and Europe) and an optional VesselFinder map."),
        ("Why can't I see a ship?", "AIS coverage depends on receiving stations. A ship may be out of range, have its transponder off, or its data may be delayed."),
        ("Can I use Baltic AIS for navigation?", "No. It is an informational tool, not an approved navigation system."),
    ]
    body = f"""<section class="hero"><div class="wrap hero-grid"><div><h1>The Baltic Sea.<br>In one place.</h1><p class="lead">Follow ship traffic live, explore marine weather and check winter navigation information with Baltic AIS, a free map that works well on a phone.</p><div class="actions"><a class="button" href="/map">Open AIS map <span aria-hidden="true">→</span></a><a class="button secondary" href="/ports">Explore ports</a></div><p class="hero-note">Free access · No account required · Ship Eco mode</p></div><aside class="hero-panel"><h2>Designed for life at sea</h2><dl><div><dt>Ship tracking</dt><dd>Search by vessel name or MMSI</dd></div><div><dt>Ship Eco mode</dt><dd>Fewer AIS updates on limited internet</dd></div><div><dt>Data coverage</dt><dd>Northern Baltic from Digitraffic, the rest from Open Waters AIS</dd></div></dl><a href="/about">Understand the data <span aria-hidden="true">→</span></a></aside></div></section>
<section class="wrap section"><h2>Explore the Baltic region</h2><div class="cards"><article class="card"><h3>Ship tracking</h3><p>See vessel positions, ship details and movement on the interactive map.</p><a class="text-link" href="/map">Open ship map <span aria-hidden="true">→</span></a></article><article class="card"><h3>Baltic ports</h3><p>Port guides with facts, webcams and a direct link to ships in the port area.</p><a class="text-link" href="/ports">Browse ports <span aria-hidden="true">→</span></a></article><article class="card"><h3>Marine weather</h3><p>Precipitation radar, forecast wind and wave layers in the map.</p><a class="text-link" href="/weather">View weather guide <span aria-hidden="true">→</span></a></article><article class="card"><h3>Sea ice &amp; icebreakers</h3><p>Winter navigation data and links to official ice charts.</p><a class="text-link" href="/ice">View ice information <span aria-hidden="true">→</span></a></article></div></section>
<section class="wrap section"><h2>Live ships in Baltic ports</h2>{port_cards('en')}</section>
<section class="wrap section split"><div><h2>Less data on board</h2><p>Turn on Ship Eco mode in the map to get regional AIS snapshots once a minute instead of a continuous stream. Weather layers refresh less often too, and the map shows an estimated data counter.</p><a class="text-link" href="/about#eco">Read about Ship Eco mode →</a></div><div><h2>Keep the map on your phone</h2><p>On iPhone, open the AIS map in Safari and use Share → Add to Home Screen. On a compatible Mac, use Safari's Add to Dock. You still need an internet connection for current data.</p><a class="text-link" href="/map">Open the web app →</a></div></section>
<section class="wrap section readable"><h2>Questions</h2>{faq_html(qas)}</section>
<section class="wrap section notice"><strong>Coverage &amp; safety</strong><p>AIS reports are not a complete traffic picture. Third-party data can be delayed, unavailable or inaccurate. Baltic AIS is an informational tool, not an approved navigation system.</p></section>"""
    page(lang="en", path="/", alt="/pl/", current="home",
         title="Baltic AIS – Live Ship Tracking Map for the Baltic Sea",
         desc="Free live AIS ship map for the Baltic Sea: vessel positions, port guides, marine weather and sea ice. Works on iPhone, with a low-data Ship Eco mode.",
         body=body, jsonld=[WEBSITE_LD, faq_ld(qas)])


def home_pl():
    qas = [
        ("Czy Baltic AIS jest darmowy?", "Tak. Mapa i wszystkie strony są bezpłatne i nie wymagają zakładania konta."),
        ("Skąd pochodzą dane o statkach?", "Z fińskiego Digitraffic (najdokładniejsze na północnym Bałtyku), ze strumienia Open Waters AIS (reszta Bałtyku i Europy) i opcjonalnie z mapy VesselFinder."),
        ("Dlaczego nie widzę jakiegoś statku?", "Zasięg AIS zależy od stacji odbiorczych. Statek może być poza zasięgiem, mieć wyłączony nadajnik albo jego dane mogą być opóźnione."),
        ("Czy mogę używać Baltic AIS do nawigacji?", "Nie. To narzędzie informacyjne, a nie zatwierdzony system nawigacyjny."),
        ("Jak dodać mapę do ekranu iPhone'a?", "Otwórz mapę w Safari, stuknij Udostępnij i wybierz Do ekranu początkowego."),
    ]
    body = f"""<section class="hero"><div class="wrap hero-grid"><div><h1>Statki na Bałtyku na żywo</h1><p class="lead">Baltic AIS to darmowa mapa statków na Bałtyku. Zobacz, gdzie teraz płyną promy, kontenerowce i tankowce, sprawdź pogodę na morzu i sytuację lodową. Działa wygodnie na telefonie.</p><div class="actions"><a class="button" href="/map">Otwórz mapę statków <span aria-hidden="true">→</span></a><a class="button secondary" href="/pl/porty">Zobacz porty</a></div><p class="hero-note">Za darmo · Bez konta · Tryb Ship Eco</p></div><aside class="hero-panel"><h2>Stworzone z myślą o morzu</h2><dl><div><dt>Śledzenie statków</dt><dd>Szukaj po nazwie statku lub numerze MMSI</dd></div><div><dt>Tryb Ship Eco</dt><dd>Mniej danych przy słabym internecie na statku</dd></div><div><dt>Zasięg danych</dt><dd>Północny Bałtyk z Digitraffic, reszta z Open Waters AIS</dd></div></dl><a href="/pl/o-projekcie">Skąd są dane <span aria-hidden="true">→</span></a></aside></div></section>
<section class="wrap section readable" id="o-projekcie"><h2>Czym jest Baltic AIS?</h2><p>Każdy większy statek wysyła przez radio sygnał AIS (Automatic Identification System) z nazwą, pozycją, kursem i prędkością. Stacje na lądzie odbierają te sygnały, a Baltic AIS pokazuje je na jednej, prostej mapie. Kliknij statek, żeby zobaczyć jego nazwę, typ, prędkość i port docelowy.</p><p>Na mapie są też warstwy pogody (wiatr, fale, radar opadów) i lodu, a tryb Ship Eco ogranicza zużycie danych, gdy internet na statku jest słaby lub drogi.</p></section>
<section class="wrap section"><h2>Co znajdziesz na stronie</h2><div class="cards"><article class="card"><h3>Mapa statków</h3><p>Pozycje statków na żywo, szczegóły statku i jego ostatnia trasa.</p><a class="text-link" href="/map">Otwórz mapę <span aria-hidden="true">→</span></a></article><article class="card"><h3>Porty Bałtyku</h3><p>Opisy portów, ciekawostki, kamery i mapa statków w okolicy portu.</p><a class="text-link" href="/pl/porty">Zobacz porty <span aria-hidden="true">→</span></a></article><article class="card"><h3>Pogoda na morzu</h3><p>Wiatr, fale i radar opadów jako warstwy na mapie.</p><a class="text-link" href="/pl/pogoda">Pogoda <span aria-hidden="true">→</span></a></article><article class="card"><h3>Lód i lodołamacze</h3><p>Informacje o żegludze zimowej i oficjalne mapy lodowe.</p><a class="text-link" href="/pl/lod">Lód <span aria-hidden="true">→</span></a></article></div></section>
<section class="wrap section"><h2>Statki w portach na żywo</h2>{port_cards('pl')}</section>
<section class="wrap section readable" id="autor"><h2>O autorze</h2><p>Baltic AIS to prywatny, niekomercyjny projekt Krzyśka. Strona powstaje krok po kroku jako nauka tworzenia stron internetowych, map i pozycjonowania w Google. Kod jest otwarty i dostępny na <a href="{GITHUB}">GitHubie</a>.</p></section>
<section class="wrap section readable"><h2>Najczęstsze pytania</h2>{faq_html(qas)}</section>
<section class="wrap section notice"><strong>Zasięg i bezpieczeństwo</strong><p>Dane AIS nie dają pełnego obrazu ruchu. Dane zewnętrzne mogą być opóźnione, niedostępne lub niedokładne. Baltic AIS to narzędzie informacyjne, a nie zatwierdzony system nawigacyjny.</p></section>"""
    ld = dict(WEBSITE_LD)
    page(lang="pl", path="/pl/", alt="/", current="home",
         title="Statki na Bałtyku na żywo – darmowa mapa AIS | Baltic AIS",
         desc="Darmowa mapa statków na Bałtyku na żywo: pozycje AIS, porty Gdańsk, Gdynia, Szczecin i inne, pogoda na morzu i lód. Działa na iPhonie, bez konta.",
         body=body, jsonld=[ld, faq_ld(qas)])


# ---------------------------------------------------------------- port pages
def port_index(lang):
    if lang == "pl":
        rows = "".join(
            f'<tr><th scope="row"><a href="/pl/porty/{p["slug"]}">{p["name_pl"]}</a></th><td>{p["country_pl"]}</td>'
            f'<td>{"<code>" + p["locode"] + "</code>" if p["locode"] else "–"}</td>'
            f'<td><a href="{maplink(p["lat"], p["lon"])}" aria-label="Statki w okolicy: {p["name_pl"]}">Mapa →</a></td></tr>'
            for p in PORTS)
        body = f"""<section class="page-intro"><div class="wrap"><h1>Porty Bałtyku – statki na żywo</h1><p class="lead">Wybierz port, żeby przeczytać o nim kilka słów, zobaczyć kamerę i otworzyć mapę statków w jego okolicy.</p></div></section><section class="wrap section"><div class="table-wrap"><table><caption>Porty i kody UN/LOCODE</caption><thead><tr><th scope="col">Port</th><th scope="col">Kraj</th><th scope="col">UN/LOCODE</th><th scope="col">Mapa</th></tr></thead><tbody>{rows}</tbody></table></div><p class="small">Kody: <a href="https://service.unece.org/trade/locode/">UNECE UN/LOCODE</a>. Mapa otwiera się na przybliżonym obszarze portu, nie na konkretnym nabrzeżu.</p><h2>Czym jest UN/LOCODE?</h2><p>UN/LOCODE to pięcioznakowy kod miejsca w handlu i transporcie: dwie litery kraju i trzy litery miejsca, na przykład PLGDN dla Gdańska. Kody spotkasz w danych AIS jako port docelowy statku.</p><a class="button" href="/map">Otwórz mapę statków <span aria-hidden="true">→</span></a></section>"""
        c_html, c_ld = crumbs("pl", [("Start", "/pl/"), ("Porty", "/pl/porty")])
        page(lang="pl", path="/pl/porty", alt="/ports", current="ports",
             title="Porty Bałtyku – statki na żywo i kody UN/LOCODE | Baltic AIS",
             desc="Porty Bałtyku na żywo: Gdańsk, Gdynia, Szczecin, Świnoujście, Hel, Helsinki, Tallinn, Ryga i inne. Opisy, ciekawostki, kamery i mapa statków AIS.",
             body=c_html + body, jsonld=[c_ld])
    else:
        rows = "".join(
            f'<tr><th scope="row"><a href="/ports/{slug_en(p)}">{p["name_en"]}</a></th><td>{p["country_en"]}</td>'
            f'<td>{"<code>" + p["locode"] + "</code>" if p["locode"] else "–"}</td>'
            f'<td><a href="{maplink(p["lat"], p["lon"])}" aria-label="Ships near {p["name_en"]}">Map →</a></td></tr>'
            for p in PORTS)
        body = f"""<section class="page-intro"><div class="wrap"><h1>Baltic Sea ports – live ships</h1><p class="lead">Pick a port to read a short guide, open a webcam and see the ships in the port area on the AIS map.</p></div></section><section class="wrap section"><div class="table-wrap"><table><caption>Ports and UN/LOCODEs</caption><thead><tr><th scope="col">Port</th><th scope="col">Country</th><th scope="col">UN/LOCODE</th><th scope="col">Map</th></tr></thead><tbody>{rows}</tbody></table></div><p class="small">Codes: <a href="https://service.unece.org/trade/locode/">UNECE UN/LOCODE</a>. Map links centre on approximate port areas, not berth positions.</p><h2>What is UN/LOCODE?</h2><p>UN/LOCODE identifies locations used in international trade and transport. A five-character code combines a country code with a three-character location identifier, for example PLGDN for Gdańsk. Ships often report one as their destination in AIS.</p><a class="button" href="/map">Open Baltic AIS map <span aria-hidden="true">→</span></a></section>"""
        c_html, c_ld = crumbs("en", [("Home", "/"), ("Ports", "/ports")])
        page(lang="en", path="/ports", alt="/pl/porty", current="ports",
             title="Baltic Sea Ports – Live Ships &amp; UN/LOCODEs | Baltic AIS",
             desc="Live ships in Baltic ports: Gdańsk, Gdynia, Szczecin, Świnoujście, Helsinki, Tallinn, Riga, Klaipėda and more. Port guides, facts, webcams and AIS map.",
             body=c_html + body, jsonld=[c_ld])


def port_page(p, lang):
    pl = lang == "pl"
    name = p["name_pl"] if pl else p["name_en"]
    country = p["country_pl"] if pl else p["country_en"]
    path = f'/pl/porty/{p["slug"]}' if pl else f'/ports/{slug_en(p)}'
    alt = f'/ports/{slug_en(p)}' if pl else f'/pl/porty/{p["slug"]}'
    ml = maplink(p["lat"], p["lon"])
    facts = "".join(f"<li>{e(x)}</li>" for x in (p["facts_pl"] if pl else p["facts_en"]))
    others = "".join(
        f'<li><a href="{"/pl/porty/" + o["slug"] if pl else "/ports/" + slug_en(o)}">{o["name_pl"] if pl else o["name_en"]}</a></li>'
        for o in PORTS if o is not p)
    north = p["lat"] >= 59
    if pl:
        cam = (f'<p>Darmowy podgląd z kamery w okolicy portu: <a href="{p["cam"]}" rel="noopener">kamera {name} na żywo (Windfinder)</a>. '
               'Kamera należy do zewnętrznego serwisu i może być czasem niedostępna.</p>') if p["cam"] else \
              '<p>Nie znaleźliśmy jeszcze sprawdzonej, darmowej kamery dla tego portu.</p>'
        cov = ("Dla tego portu dane pochodzą głównie z fińskiego Digitraffic, który ma bardzo dobry zasięg na północnym Bałtyku."
               if north else "Dla tego portu dane pochodzą głównie ze strumienia Open Waters AIS. Zasięg zależy od stacji odbiorczych w okolicy.")
        body = f"""<section class="page-intro"><div class="wrap"><h1>Statki w porcie {name} na żywo</h1><p class="lead">{e(p['intro_pl'])}</p><div class="actions"><a class="button" href="{ml}">Pokaż statki przy porcie {name} <span aria-hidden="true">→</span></a>{f'<a class="button secondary" href="{p["cam"]}" rel="noopener">Kamera na żywo</a>' if p["cam"] else ''}</div></div></section>
<section class="wrap section readable"><dl class="facts-grid"><div><dt>Kraj</dt><dd>{country}</dd></div><div><dt>UN/LOCODE</dt><dd>{p['locode'] or '–'}</dd></div><div><dt>Pozycja</dt><dd>{p['lat']:.2f}° N, {p['lon']:.2f}° E</dd></div></dl>
<h2>Ciekawostki o porcie {name}</h2><ul class="source-list">{facts}</ul>
<h2>Jak oglądać statki w porcie {name}</h2><ol class="steps"><li><a href="{ml}">Otwórz mapę AIS</a>. Otworzy się od razu na okolicy portu.</li><li>Stuknij statek, żeby zobaczyć nazwę, typ, prędkość, kurs i port docelowy.</li><li>Szukasz konkretnego statku? Wpisz jego nazwę albo numer MMSI w wyszukiwarkę na górze mapy.</li><li>Na słabym internecie włącz tryb Ship Eco: mapa pobiera wtedy dane raz na minutę.</li></ol><p>{cov}</p>
<h2>Kamera i pogoda</h2>{cam}<p>Wiatr, fale i radar opadów włączysz w mapie. <a href="/pl/pogoda">Jak sprawdzić pogodę na morzu →</a></p>
<h2>Inne porty</h2><ul class="port-links">{others}</ul>
<div class="notice"><strong>Tylko informacyjnie</strong><p>Dane AIS mogą być opóźnione lub niepełne. Nie używaj tej strony do nawigacji.</p></div></section>"""
        c_html, c_ld = crumbs("pl", [("Start", "/pl/"), ("Porty", "/pl/porty"), (name, path)])
        title = f"Statki w porcie {name} na żywo – mapa AIS | Baltic AIS"
        desc = f"Zobacz statki w porcie {name} na żywo na darmowej mapie AIS. Ciekawostki o porcie{', kamera' if p['cam'] else ''} i pogoda na morzu."
    else:
        cam = (f'<p>Free view from a webcam near the port: <a href="{p["cam"]}" rel="noopener">{name} live webcam (Windfinder)</a>. '
               'The webcam belongs to an external service and may sometimes be unavailable.</p>') if p["cam"] else \
              '<p>We have not found a checked, free webcam for this port yet.</p>'
        cov = ("Ship data for this port comes mainly from Finland's Digitraffic, which has very good coverage in the northern Baltic."
               if north else "Ship data for this port comes mainly from the Open Waters AIS stream. Coverage depends on nearby receiving stations.")
        body = f"""<section class="page-intro"><div class="wrap"><h1>{name} port: live ships</h1><p class="lead">{e(p['intro_en'])}</p><div class="actions"><a class="button" href="{ml}">Show ships near {name} <span aria-hidden="true">→</span></a>{f'<a class="button secondary" href="{p["cam"]}" rel="noopener">Live webcam</a>' if p["cam"] else ''}</div></div></section>
<section class="wrap section readable"><dl class="facts-grid"><div><dt>Country</dt><dd>{country}</dd></div><div><dt>UN/LOCODE</dt><dd>{p['locode'] or '–'}</dd></div><div><dt>Position</dt><dd>{p['lat']:.2f}° N, {p['lon']:.2f}° E</dd></div></dl>
<h2>{name} port facts</h2><ul class="source-list">{facts}</ul>
<h2>How to watch ships in {name}</h2><ol class="steps"><li><a href="{ml}">Open the AIS map</a>. It opens right on the port area.</li><li>Tap a ship to see its name, type, speed, course and destination.</li><li>Looking for a particular ship? Type its name or MMSI number in the search box at the top of the map.</li><li>On a slow connection, turn on Ship Eco mode: the map then loads data once a minute.</li></ol><p>{cov}</p>
<h2>Webcam and weather</h2>{cam}<p>Wind, waves and precipitation radar can be switched on in the map. <a href="/weather">How to check marine weather →</a></p>
<h2>Other ports</h2><ul class="port-links">{others}</ul>
<div class="notice"><strong>For information only</strong><p>AIS data can be delayed or incomplete. Do not use this page for navigation.</p></div></section>"""
        c_html, c_ld = crumbs("en", [("Home", "/"), ("Ports", "/ports"), (name, path)])
        title = f"{name} Port Live Ship Tracker – AIS Map | Baltic AIS"
        desc = f"See ships in {name} port live on a free AIS map. Port facts{', a live webcam' if p['cam'] else ''} and marine weather for {name}, {country}."
    place = {"@context": "https://schema.org", "@type": "Place", "name": ("Port " + name) if pl else (name + " port"),
             "url": BASE + path, "geo": {"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lon"]},
             "address": {"@type": "PostalAddress", "addressLocality": name, "addressCountry": p["cc"]}}
    page(lang=lang, path=path, alt=alt, current="ports", title=title, desc=desc, body=c_html + body, jsonld=[c_ld, place])


# ---------------------------------------------------------------- other pages
def weather():
    body_en = """<section class="page-intro"><div class="wrap"><h1>Baltic Sea marine weather</h1><p class="lead">Wind, waves and air temperature right now in sea areas across the Baltic.</p></div></section><section class="wrap section"><h2>Weather now</h2><div id="wxNow" class="wx-now" aria-live="polite"><noscript><p class="wx-status">Turn on JavaScript to see the current weather.</p></noscript></div><div class="actions wx-actions"><a class="button" href="/map?layer=wind">Wind &amp; waves map <span aria-hidden="true">→</span></a><a class="button secondary" href="/map?layer=radar">Precipitation radar</a></div><script src="/weather-now.js" defer></script></section><section class="wrap section"><div class="cards two"><article class="card"><h3>Wind &amp; waves</h3><p>The map's Wind &amp; waves control uses Open-Meteo forecast data. Pick a forecast time with its slider; forecast points depend on the map area.</p><a class="text-link" href="/map">Open map <span aria-hidden="true">→</span></a></article><article class="card"><h3>Precipitation radar</h3><p>The Precipitation radar control shows RainViewer radar frames. Radar coverage and frame availability vary.</p><a class="text-link" href="/map">Open map <span aria-hidden="true">→</span></a></article></div><h2>How to view marine weather</h2><ol class="steps"><li>Open the AIS map and zoom to the sea area you are interested in.</li><li>Turn on Wind &amp; waves or Precipitation radar in the map controls.</li><li>Check the forecast time shown and switch layers off when you no longer need them.</li></ol><h2>Original data sources</h2><ul class="source-list"><li><a href="https://open-meteo.com/en/docs/marine-weather-api">Open-Meteo marine forecast</a> — modelled marine conditions.</li><li><a href="https://www.rainviewer.com/">RainViewer</a> — precipitation radar.</li><li><a href="https://en.ilmatieteenlaitos.fi/marine-weather">Finnish Meteorological Institute marine weather</a> — official weather information.</li></ul><div class="notice"><strong>Weather data limitation</strong><p>Model forecasts and radar are not a substitute for official warnings or the ship's approved weather and navigation procedures.</p></div><a class="button" href="/map">Open AIS weather map <span aria-hidden="true">→</span></a></section>"""
    page(lang="en", path="/weather", alt="/pl/pogoda", current="weather",
         title="Baltic Sea Marine Weather – Wind, Waves &amp; Radar | Baltic AIS",
         desc="How to view wind, wave and precipitation radar layers on the Baltic AIS map, with links to the original marine weather sources.",
         body=body_en)
    body_pl = """<section class="page-intro"><div class="wrap"><h1>Pogoda na Bałtyku – wiatr, fale i radar</h1><p class="lead">Wiatr, fale i temperatura powietrza teraz, w różnych miejscach Bałtyku.</p></div></section><section class="wrap section"><h2>Pogoda teraz</h2><div id="wxNow" class="wx-now" aria-live="polite"><noscript><p class="wx-status">Włącz JavaScript, żeby zobaczyć aktualną pogodę.</p></noscript></div><div class="actions wx-actions"><a class="button" href="/map?layer=wind">Mapa wiatru i fal <span aria-hidden="true">→</span></a><a class="button secondary" href="/map?layer=radar">Radar opadów</a></div><script src="/weather-now.js" defer></script></section><section class="wrap section"><div class="cards two"><article class="card"><h3>Wiatr i fale</h3><p>Przycisk Wind &amp; waves w mapie pokazuje prognozę z Open-Meteo. Suwakiem wybierasz godzinę prognozy; punkty prognozy zależą od widocznego obszaru.</p><a class="text-link" href="/map">Otwórz mapę <span aria-hidden="true">→</span></a></article><article class="card"><h3>Radar opadów</h3><p>Przycisk Precipitation radar pokazuje obrazy radarowe z RainViewer. Zasięg radaru i dostępność obrazów bywają różne.</p><a class="text-link" href="/map">Otwórz mapę <span aria-hidden="true">→</span></a></article></div><h2>Jak sprawdzić pogodę na morzu</h2><ol class="steps"><li>Otwórz mapę AIS i przybliż interesujący cię akwen.</li><li>Włącz w mapie Wind &amp; waves albo Precipitation radar.</li><li>Sprawdź godzinę prognozy i wyłącz warstwę, gdy nie jest już potrzebna.</li></ol><h2>Źródła danych</h2><ul class="source-list"><li><a href="https://open-meteo.com/en/docs/marine-weather-api">Open-Meteo</a> — modelowa prognoza morska.</li><li><a href="https://www.rainviewer.com/">RainViewer</a> — radar opadów.</li><li><a href="https://en.ilmatieteenlaitos.fi/marine-weather">Fiński Instytut Meteorologiczny</a> — oficjalna pogoda morska.</li><li><a href="https://baltyk.imgw.pl/">IMGW Bałtyk</a> — polskie prognozy i ostrzeżenia dla Bałtyku.</li></ul><div class="notice"><strong>Ograniczenia danych pogodowych</strong><p>Prognozy modelowe i radar nie zastępują oficjalnych ostrzeżeń ani procedur pogodowych i nawigacyjnych statku.</p></div><a class="button" href="/map">Otwórz mapę z pogodą <span aria-hidden="true">→</span></a></section>"""
    page(lang="pl", path="/pl/pogoda", alt="/weather", current="weather",
         title="Pogoda na Bałtyku – wiatr, fale i radar na mapie | Baltic AIS",
         desc="Jak sprawdzić pogodę na Bałtyku: prognoza wiatru i fal oraz radar opadów na mapie statków AIS, z linkami do oficjalnych źródeł.",
         body=body_pl)


def ice():
    body_en = """<section class="page-intro"><div class="wrap"><h1>Baltic Sea ice &amp; icebreakers</h1><p class="lead">Find winter navigation information, icebreaker reports and the official ice chart.</p></div></section><section class="wrap section"><div class="cards two"><article class="card"><h3>Winter navigation map</h3><p>Select Ice in Baltic AIS to show route data and icebreakers from the Finnish data feed. You can close Ice info without turning off the layer.</p><a class="text-link" href="/map">Open ice map <span aria-hidden="true">→</span></a></article><article class="card"><h3>Official Baltic Sea ice chart</h3><p>The Finnish Meteorological Institute publishes ice charts with the ice situation, icebreaker positions and assistance restrictions.</p><a class="text-link" href="https://en.ilmatieteenlaitos.fi/ice-conditions/">Open official ice chart <span aria-hidden="true">→</span></a></article></div><h2>Using the Ice layer</h2><ol class="steps"><li>Open the AIS map and select Ice.</li><li>Open or close the Ice info panel independently of the layer.</li><li>Check the status of the winter navigation feed. If data is unavailable, use the original sources.</li></ol><p>The app shows ice routes and icebreaker reports. It does not reproduce the full official ice chart or every current restriction.</p><h2>Original data sources</h2><ul class="source-list"><li><a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic winter navigation data</a></li><li><a href="https://en.ilmatieteenlaitos.fi/ice-conditions/">Finnish Meteorological Institute – ice conditions</a></li></ul><div class="notice"><strong>For information only</strong><p>Check current ice conditions and restrictions in official sources. The app is not approved for navigation.</p></div><a class="button" href="/map">Open AIS map <span aria-hidden="true">→</span></a></section>"""
    page(lang="en", path="/ice", alt="/pl/lod", current="ice",
         title="Baltic Sea Ice Map &amp; Icebreakers | Baltic AIS",
         desc="Baltic Sea ice and icebreakers: winter navigation routes and icebreaker positions on the AIS map, plus links to the official ice chart.",
         body=body_en)
    body_pl = """<section class="page-intro"><div class="wrap"><h1>Lód na Bałtyku i lodołamacze</h1><p class="lead">Informacje o żegludze zimowej, pozycje lodołamaczy i oficjalna mapa lodowa.</p></div></section><section class="wrap section"><div class="cards two"><article class="card"><h3>Mapa żeglugi zimowej</h3><p>Włącz w mapie przycisk Ice, żeby zobaczyć trasy zimowe i lodołamacze z fińskiego Digitraffic. Panel Ice info możesz zamknąć bez wyłączania warstwy.</p><a class="text-link" href="/map">Otwórz mapę lodu <span aria-hidden="true">→</span></a></article><article class="card"><h3>Oficjalna mapa lodowa Bałtyku</h3><p>Fiński Instytut Meteorologiczny publikuje mapy lodowe z sytuacją lodową, pozycjami lodołamaczy i ograniczeniami żeglugi.</p><a class="text-link" href="https://en.ilmatieteenlaitos.fi/ice-conditions/">Oficjalna mapa lodowa <span aria-hidden="true">→</span></a></article></div><h2>Jak używać warstwy lodu</h2><ol class="steps"><li>Otwórz mapę AIS i wybierz Ice.</li><li>Panel Ice info otwierasz i zamykasz niezależnie od warstwy.</li><li>Sprawdź stan danych o żegludze zimowej. Gdy są niedostępne, skorzystaj z oficjalnych źródeł.</li></ol><p>Mapa pokazuje trasy zimowe i raporty lodołamaczy. Nie zastępuje pełnej oficjalnej mapy lodowej i nie pokazuje wszystkich ograniczeń.</p><h2>Źródła danych</h2><ul class="source-list"><li><a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic – żegluga zimowa</a></li><li><a href="https://en.ilmatieteenlaitos.fi/ice-conditions/">Fiński Instytut Meteorologiczny – warunki lodowe</a></li></ul><div class="notice"><strong>Tylko informacyjnie</strong><p>Aktualną sytuację lodową i ograniczenia sprawdzaj w oficjalnych źródłach. Aplikacja nie jest zatwierdzona do nawigacji.</p></div><a class="button" href="/map">Otwórz mapę AIS <span aria-hidden="true">→</span></a></section>"""
    page(lang="pl", path="/pl/lod", alt="/ice", current="ice",
         title="Lód na Bałtyku i lodołamacze – mapa | Baltic AIS",
         desc="Sytuacja lodowa na Bałtyku: trasy żeglugi zimowej i pozycje lodołamaczy na mapie AIS oraz linki do oficjalnej mapy lodowej.",
         body=body_pl)


def about():
    src_en = """<ul class="source-list"><li><a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic</a> — main AIS and winter navigation feed, strongest in the northern Baltic (CC BY 4.0).</li><li><a href="https://openwaters.io/ais/">Open Waters AIS</a> — ships in the rest of the Baltic and Europe. Contains information from the Open Waters AIS volunteer database, made available under the Open Database Licence (ODbL), with data from AISHub contributors.</li><li><a href="https://www.vesselfinder.com/">VesselFinder</a> — optional embedded map for the whole Baltic and for finding a ship by MMSI. Availability and terms are controlled by VesselFinder.</li><li><a href="https://open-meteo.com/">Open-Meteo</a> — wind and marine forecast data.</li><li><a href="https://www.rainviewer.com/">RainViewer</a> — precipitation radar.</li><li><a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, <a href="https://www.openseamap.org/">OpenSeaMap</a> and Esri — map layers. Attribution appears in the map.</li><li><a href="https://service.unece.org/trade/locode/">UNECE</a> — port location codes.</li><li><a href="https://www.windfinder.com/">Windfinder</a> — links to free port webcams.</li></ul>"""
    body_en = f"""<section class="page-intro"><div class="wrap"><h1>About Baltic AIS</h1><p class="lead">A free web-based ship tracking project for the Baltic Sea, built to be easy to use on phones and computers.</p></div></section><section class="wrap section readable"><h2 id="author">About the author</h2><p>Baltic AIS is a private, non-commercial project by Krzysiek. The site is being built step by step as a way to learn web development, maps and search engine optimisation. The code is open on <a href="{GITHUB}">GitHub</a>.</p><h2 id="eco">Ship Eco mode</h2><p>Ship Eco switches the main AIS feed from a continuous stream to regional snapshots, normally refreshed every 60 seconds while the map is visible. It also refreshes some weather layers less often and starts with fewer map layers turned on.</p><p>The API/MQTT counter estimates decoded API data and incoming MQTT message bytes. It does not measure total network traffic: map tiles, embedded services, compression and connection overhead are not included.</p><h2>Data sources and coverage</h2>{src_en}<h2>Privacy and data use</h2><p>The portal pages do not load live map services. When you open the map, your browser connects to external data and map providers, which may receive connection information such as your IP address. Map preferences are saved locally in your browser.</p><h2>Project and feedback</h2><p>Visit the <a href="{GITHUB}">Baltic AIS source repository</a> to look at the code or report an issue.</p><h2>Limitations</h2><p>Coverage is incomplete, positions and forecasts may be delayed, and third-party services may change. This project is for information only, not for navigation or collision avoidance.</p><a class="button" href="/map">Open AIS map <span aria-hidden="true">→</span></a></section>"""
    person = {"@context": "https://schema.org", "@type": "AboutPage", "url": BASE + "/about",
              "about": {"@type": "WebSite", "name": "Baltic AIS", "url": BASE + "/"},
              "author": {"@type": "Person", "name": "Krzysiek", "sameAs": ["https://github.com/lkrzysiek-commits"]}}
    page(lang="en", path="/about", alt="/pl/o-projekcie", current="about",
         title="About Baltic AIS – Author, Data Sources &amp; Ship Eco",
         desc="Who makes Baltic AIS, where its ship and weather data comes from, how complete the AIS coverage is, and how the low-data Ship Eco mode works.",
         body=body_en, jsonld=[person])
    src_pl = """<ul class="source-list"><li><a href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic Digitraffic</a> — główne źródło AIS i danych o żegludze zimowej, najlepszy zasięg na północnym Bałtyku (CC BY 4.0).</li><li><a href="https://openwaters.io/ais/">Open Waters AIS</a> — statki na reszcie Bałtyku i w Europie. Zawiera informacje z wolontariackiej bazy Open Waters AIS udostępnionej na licencji Open Database Licence (ODbL), z danymi od uczestników AISHub.</li><li><a href="https://www.vesselfinder.com/">VesselFinder</a> — opcjonalna osadzona mapa całego Bałtyku i wyszukiwanie statku po MMSI. Dostępność i warunki zależą od VesselFinder.</li><li><a href="https://open-meteo.com/">Open-Meteo</a> — prognoza wiatru i fal.</li><li><a href="https://www.rainviewer.com/">RainViewer</a> — radar opadów.</li><li><a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, <a href="https://www.openseamap.org/">OpenSeaMap</a> i Esri — warstwy mapy. Atrybucja jest widoczna na mapie.</li><li><a href="https://service.unece.org/trade/locode/">UNECE</a> — kody portów UN/LOCODE.</li><li><a href="https://www.windfinder.com/">Windfinder</a> — linki do darmowych kamer w portach.</li></ul>"""
    body_pl = f"""<section class="page-intro"><div class="wrap"><h1>O projekcie Baltic AIS</h1><p class="lead">Darmowa mapa statków na Bałtyku, zrobiona tak, żeby wygodnie działała na telefonie i komputerze.</p></div></section><section class="wrap section readable"><h2 id="autor">O autorze</h2><p>Baltic AIS to prywatny, niekomercyjny projekt Krzyśka. Strona powstaje krok po kroku jako nauka tworzenia stron internetowych, map i pozycjonowania w Google. Kod jest otwarty i dostępny na <a href="{GITHUB}">GitHubie</a>.</p><h2 id="eco">Tryb Ship Eco</h2><p>Ship Eco zamienia ciągły strumień danych AIS na migawki obszaru, zwykle odświeżane co 60 sekund, gdy mapa jest widoczna. Rzadziej odświeża też niektóre warstwy pogody i startuje z mniejszą liczbą włączonych warstw.</p><p>Licznik API/MQTT szacuje ilość pobranych danych z API i wiadomości MQTT. Nie liczy całego ruchu sieciowego: kafelki mapy, osadzone serwisy, kompresja i narzut połączeń nie są wliczane.</p><h2>Źródła danych i zasięg</h2>{src_pl}<h2>Prywatność</h2><p>Strony portalu nie ładują żadnych zewnętrznych serwisów. Gdy otworzysz mapę, przeglądarka łączy się z dostawcami danych i map, którzy mogą zobaczyć np. twój adres IP. Ustawienia mapy są zapisywane tylko w twojej przeglądarce.</p><h2>Kod i uwagi</h2><p>Kod znajdziesz w <a href="{GITHUB}">repozytorium Baltic AIS</a>. Tam też możesz zgłosić błąd.</p><h2>Ograniczenia</h2><p>Zasięg jest niepełny, pozycje i prognozy mogą być opóźnione, a zewnętrzne serwisy mogą się zmieniać. Projekt służy tylko do celów informacyjnych, nie do nawigacji ani unikania kolizji.</p><a class="button" href="/map">Otwórz mapę AIS <span aria-hidden="true">→</span></a></section>"""
    person_pl = dict(person, url=BASE + "/pl/o-projekcie")
    page(lang="pl", path="/pl/o-projekcie", alt="/about", current="about",
         title="O projekcie Baltic AIS – autor, źródła danych i Ship Eco",
         desc="Kto tworzy Baltic AIS, skąd pochodzą dane o statkach i pogodzie, jaki jest zasięg AIS i jak działa oszczędny tryb Ship Eco.",
         body=body_pl, jsonld=[person_pl])


def sitemap():
    urls = []
    for path, en_path, pl_path in PAGES:
        urls.append(
            f"  <url>\n    <loc>{BASE}{path}</loc>\n    <lastmod>{TODAY}</lastmod>\n"
            f'    <xhtml:link rel="alternate" hreflang="en" href="{BASE}{en_path}"/>\n'
            f'    <xhtml:link rel="alternate" hreflang="pl" href="{BASE}{pl_path}"/>\n'
            f'    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE}{en_path}"/>\n  </url>')
    urls.append(f"  <url>\n    <loc>{BASE}/map</loc>\n    <lastmod>{TODAY}</lastmod>\n  </url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
           + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)


if __name__ == "__main__":
    home_en(); home_pl()
    port_index("en"); port_index("pl")
    for p in PORTS:
        port_page(p, "en"); port_page(p, "pl")
    weather(); ice(); about()
    sitemap()
    print(f"{len(PAGES)} pages + sitemap.xml")
