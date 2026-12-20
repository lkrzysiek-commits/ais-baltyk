#!/usr/bin/env python3
"""Builds data/regzones/*.geojson: regulatory sea areas for the map (MARPOL, Load Lines, BWM).

Every boundary below comes from the text of a convention (cited next to it). Where a
regulation describes the boundary by a coastline ("on the Norwegian coast", "the Baltic Sea
proper"), the polygon is closed by construction points placed on land; they carry no
legal meaning and disappear when the polygon is clipped with the Natural Earth coastline.

Outputs per feature:
  geometry        display geometry, clipped with Natural Earth 1:10m land, simplified
  properties.calc unclipped polygon used by the route planner (so legs near the coast or
                  in canals are not lost to generalised coastline). Only for areas whose
                  limits are defined by lines, not by distance from land.

Requirements: Python 3.10+, shapely>=2, pyproj. Natural Earth 1:10m GeoJSON (public domain):
  git clone --depth 1 --filter=blob:none --sparse https://github.com/nvkelso/natural-earth-vector
  git -C natural-earth-vector sparse-checkout set --no-cone /geojson/ne_10m_land.geojson \
      /geojson/ne_10m_minor_islands.geojson /geojson/ne_10m_bathymetry_K_200.geojson
Run:  python3 tools/build_regzones.py /path/to/natural-earth-vector
"""
import json, sys, pathlib
from shapely.geometry import shape, mapping, Polygon, box
from shapely.ops import unary_union, transform
from shapely import prepared, Point
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'regzones'
NE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'natural-earth-vector') / 'geojson'

# Extent of the data set (lon/lat). Outside it the planner reports "no data".
BBOX = (-20.0, 46.0, 31.0, 68.0)
SKAW = 57 + 44.8 / 60          # MARPOL Annex I reg. 1.11.2 / Annex V: parallel of the Skaw, 57°44.8'N
NM = 1852.0
SIMPLIFY = 0.008               # degrees (~0.5–0.9 km) for display geometry

def dm(d, m=0):
    return d + m / 60

def load(name):
    g = json.loads((NE / name).read_text())
    return unary_union([shape(f['geometry']) for f in g['features']])

land_all = unary_union([load('ne_10m_land.geojson'), load('ne_10m_minor_islands.geojson')])
ext = box(BBOX[0] - 15, BBOX[1] - 8, BBOX[2] + 10, BBOX[3] + 8)
land_ext = land_all.intersection(ext)
LAND = land_ext.intersection(box(*BBOX))
LANDP = prepared.prep(land_ext)
DEEP = load('ne_10m_bathymetry_K_200.geojson').intersection(box(*BBOX))   # deeper than 200 m

def must_be_land(ring, label):
    """Construction points must lie on land, otherwise they would invent a sea boundary."""
    for x, y in ring:
        if not LANDP.contains(Point(x, y)):
            raise SystemExit(f'{label}: construction point {x},{y} is not on land')

# --- shared construction lines through land -------------------------------------------------
# Jutland / Schleswig-Holstein: separates the Baltic Sea area (Kattegat, Belts) from the North Sea.
# It crosses the Limfjord near Løgstør (approximation, the conventions do not split the Limfjord).
JUTLAND = [(10.25, 57.45), (9.55, 57.15), (9.35, 56.55), (9.25, 55.6), (9.35, 54.95), (9.45, 54.35), (9.3, 53.6)]
# Sweden, from the Skaw parallel north to Norway (inland, east of the Swedish west coast).
SWEDEN = [(12.3, SKAW), (12.6, 59.0), (12.4, 60.5)]

# --- MARPOL: Baltic Sea area -----------------------------------------------------------------
# "the Baltic Sea proper with the Gulf of Bothnia, the Gulf of Finland and the entrance to the
# Baltic Sea bounded by the parallel of the Skaw in the Skagerrak at 57°44.8'N"
# (MARPOL Annex I reg. 1.11.2; same wording in Annex V and in 33 CFR 151.06(a)(2)).
BALTIC = [(10.62, SKAW), *SWEDEN, (16.0, 64.5), (19.5, 67.0), (26.0, 67.0), (30.5, 66.0),
          (30.0, 62.0), (30.9, 60.4), (30.9, 59.4), (28.0, 56.0), (20.0, 53.0), (14.0, 53.0),
          (11.0, 53.2), *reversed(JUTLAND), (10.62, SKAW)]
must_be_land([p for p in BALTIC if p not in ((10.62, SKAW),)][1:], 'Baltic')

# --- MARPOL: North Sea area ------------------------------------------------------------------
# "(i) the North Sea southwards of latitude 62°N and eastwards of longitude 4°W; (ii) the
# Skagerrak, the southern limit of which is determined east of the Skaw by latitude 57°44.8'N;
# (iii) the English Channel and its approaches eastwards of longitude 5°W and northwards of
# latitude 48°30'N" (MARPOL Annex V; Annex VI reg. 13/14 use it for the North Sea ECA;
# text: 33 CFR 151.06(a)(11)).
GB = [(-5.0, 50.33), (-4.5, 50.55), (-3.6, 50.95), (-2.7, 51.12), (-2.0, 51.5), (-2.2, 52.5),
      (-2.3, 54.0), (-3.0, 55.45), (-3.9, 55.8), (-4.1, 56.4), (-5.0, 57.45), (-4.3, 58.2), (-4.0, 58.42)]
NORTH_SEA = [(-4.0, 62.0), (9.5, 62.0), *reversed(SWEDEN), (10.62, SKAW), *JUTLAND,
             (6.5, 52.3), (4.5, 51.2), (2.5, 50.3), (0.5, 49.2), (-1.5, 48.7), (-3.5, 48.5),
             (-4.3, 48.5), (-5.0, 48.5), *GB, (-4.0, 62.0)]
must_be_land([(9.5, 62.0), (6.5, 52.3), (4.5, 51.2), (2.5, 50.3), (0.5, 49.2), (-1.5, 48.7),
              (-3.5, 48.5), (-4.3, 48.5), *GB[1:-1], *JUTLAND, *SWEDEN[1:]], 'North Sea')

# --- MARPOL Annex I: North West European waters ----------------------------------------------
# Points (33 CFR 151.06(a)(8), MARPOL Annex I reg. 1.11.5): 48°27'N on the French coast;
# 48°27'N 006°25'W; 49°52'N 007°44'W; 50°30'N 012°W; 56°30'N 012°W; 62°N 003°W;
# 62°N on the Norwegian coast; 57°44.8'N on the Danish and Swedish coasts.
NWEW = [(-4.4, dm(48, 27)), (-dm(6, 25), dm(48, 27)), (-dm(7, 44), dm(49, 52)), (-12.0, 50.5),
        (-12.0, 56.5), (-3.0, 62.0), (9.5, 62.0), *reversed(SWEDEN), (10.62, SKAW), *JUTLAND,
        (6.5, 52.3), (4.5, 51.2), (2.5, 50.3), (0.5, 49.2), (-1.5, 48.7), (-3.5, 48.5), (-4.4, dm(48, 27))]
must_be_land([(-4.4, dm(48, 27)), (9.5, 62.0)], 'NWEW')

# --- Load Lines (ICLL 1966 Annex II, text: 46 CFR 42.30-5, 42.30-30, 42.30-35) ---------------
# Zone I: 50°W from Greenland to 45°N, 45°N to 15°W, 15°W to 60°N, 60°N to the Greenwich
# meridian, then that meridian northwards. Within BBOX: west of 0°, north of 60°N, east of 15°W.
ZONE1 = [(-15.0, 60.0), (0.0, 60.0), (0.0, BBOX[3]), (-15.0, BBOX[3])]
# Zone II: north/east of 68°30'W … 36°N … 25°W … Cape Torinana, excluding Zone I and the
# Baltic Sea bounded by the parallel of the Skaw. Within BBOX (all north of that line):
# everything except Zone I and the Baltic (Zone I's 15°W–20°W strip south of 60°N is Zone II).
bb = box(*BBOX)
p_baltic, p_ns, p_nwew, p_z1 = (Polygon(r) for r in (BALTIC, NORTH_SEA, NWEW, ZONE1))
p_z2 = bb.difference(p_z1).difference(p_baltic)
for n, p in (('baltic', p_baltic), ('ns', p_ns), ('nwew', p_nwew)):
    assert p.is_valid, n

# --- BWM regulation B-4.1 criteria, from Natural Earth (distance in LAEA Europe, EPSG:3035) ---
fwd = Transformer.from_crs(4326, 3035, always_xy=True).transform
inv = Transformer.from_crs(3035, 4326, always_xy=True).transform
land_m = transform(fwd, land_ext.simplify(0.01))
def far_from_land(nm):
    return bb.difference(transform(inv, land_m.buffer(nm * NM, 32)))
bwm200 = far_from_land(200).intersection(DEEP)
bwm50 = far_from_land(50).intersection(DEEP).difference(bwm200)

def clean(g):
    g = g.difference(LAND).simplify(SIMPLIFY, preserve_topology=True)
    g = g.buffer(0)
    polys = [p for p in getattr(g, 'geoms', [g]) if p.area > 0.002]   # drop slivers < ~10 km²
    return unary_union(polys)

def rnd(c):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(c[0], 4), round(c[1], 4)]
    return [rnd(x) for x in c]

def feat(geom, props, calc=None):
    g = mapping(geom)
    if calc is not None:
        props = {**props, 'calc': rnd(mapping(calc)['coordinates'])}
    return {'type': 'Feature', 'properties': props, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}}

GEOM_NOTE = ('Granica morska wg tekstu przepisu; linia brzegowa i zamknięcia przez ląd: Natural Earth 1:10m '
             '(domena publiczna), uproszczone. Geometria przybliżona, wygenerowana przez tools/build_regzones.py.')
SRC_MARPOL_SA = ['https://www.imo.org/en/ourwork/environment/pages/special-areas-marpol.aspx',
                 'https://www.law.cornell.edu/cfr/text/33/151.06']
SRC_CIRC778 = 'https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf'
SRC_SOX = 'https://www.imo.org/en/ourwork/environment/pages/sulphur-oxides-(sox)-%E2%80%93-regulation-14.aspx'
ECA_REQ = ('SOx: paliwo o zawartości siarki ≤0,10% m/m (zał. VI, prawidło 14.4.3, od 1.01.2015) albo metoda równoważna '
           '(np. płuczka spalin, prawidło 4). NOx: silniki statków zbudowanych od 1.01.2021 muszą spełniać Tier III '
           '(zał. VI, prawidło 13.5).')

def write(name, features, meta):
    fc = {'type': 'FeatureCollection', 'metadata': meta, 'features': features}
    (OUT / name).write_text(json.dumps(fc, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(name, round((OUT / name).stat().st_size / 1024), 'KB')

OUT.mkdir(parents=True, exist_ok=True)
COMMON = {'generator': 'tools/build_regzones.py', 'extent': BBOX,
          'disclaimer': 'Informacyjnie. Nie zastępuje oficjalnych map, publikacji nautycznych ani przepisów.',
          'license': 'Geometria: Natural Earth (domena publiczna) + granice z tekstów konwencji IMO. Teksty: opracowanie własne.'}

# ---------------------------------------------------------------- A: MARPOL
write('marpol.geojson', [
    feat(clean(p_baltic), {
        'id': 'baltic-sea-area', 'layer': 'marpol', 'style': 'fill', 'rule': 'eca',
        'name': 'Obszar Morza Bałtyckiego (ECA + obszar specjalny)',
        'type': 'ECA – SECA (SOx) i NECA (NOx); obszar specjalny MARPOL zał. I, IV i V',
        'legal_basis': 'MARPOL zał. VI prawidła 13 i 14 (ECA); zał. I prawidło 1.11.2, zał. IV prawidło 1.5bis/11.3, zał. V (obszary specjalne). '
                       'Granica: Morze Bałtyckie z Zatoką Botnicką, Zatoką Fińską i wejściem do Bałtyku do równoleżnika Skaw 57°44,8′N.',
        'requirements': [
            ECA_REQ,
            'Zał. I: zakaz zrzutu ładunku olejowego z rejonu ładunkowego zbiornikowców; wody zęzowe z maszynowni tylko ≤15 ppm przez urządzenie filtrujące z alarmem i automatycznym zatrzymaniem.',
            'Zał. IV: statki pasażerskie nie mogą zrzucać ścieków, chyba że przez zatwierdzoną oczyszczalnię spełniającą normy azotu i fosforu.',
            'Zał. V: zrzut odpadków zakazany z wyjątkiem resztek żywności (≥12 Mm od lądu, statek w drodze, rozdrobnione do ≤25 mm) i ograniczonych pozostałości ładunku.'],
        'effective': 'Zał. I: od 2.10.1983; zał. V: od 1.10.1989; SECA: od 19.05.2006 (0,10% S od 1.01.2015); NECA: od 1.01.2021; '
                     'zał. IV: nowe statki pasażerskie od 1.06.2019, istniejące od 1.06.2021, część istniejących od 1.06.2023.',
        'warn': ['Wymagane paliwo ≤0,10% S (lub metoda równoważna)', 'NOx Tier III dla statków zbudowanych od 1.01.2021',
                 'Obszar specjalny MARPOL zał. I, IV, V – ograniczenia zrzutów'],
        'sources': [*SRC_MARPOL_SA, SRC_CIRC778, SRC_SOX],
        'uncertain': 'Numery prawideł zał. I i IV podano według stanu wiedzy autora; daty według MEPC.1/Circ.778/Rev.5.',
        'geometry_note': GEOM_NOTE}, p_baltic),
    feat(clean(p_ns), {
        'id': 'north-sea-area', 'layer': 'marpol', 'style': 'fill', 'rule': 'eca', 'optional': True,
        'name': 'Obszar Morza Północnego (ECA + obszar specjalny zał. V)',
        'type': 'ECA – SECA (SOx) i NECA (NOx); obszar specjalny MARPOL zał. V',
        'legal_basis': 'MARPOL zał. VI prawidła 13 i 14; zał. V (obszar Morza Północnego): Morze Północne na południe od 62°N i na wschód od 4°W, '
                       'Skagerrak do 57°44,8′N na wschód od Skaw, kanał La Manche i podejścia na wschód od 5°W i na północ od 48°30′N.',
        'requirements': [ECA_REQ,
            'Zał. V: zrzut odpadków zakazany z wyjątkiem resztek żywności (≥12 Mm od lądu, statek w drodze, rozdrobnione do ≤25 mm) i ograniczonych pozostałości ładunku.'],
        'effective': 'Zał. V: od 18.02.1991; SECA: od 22.11.2007 (0,10% S od 1.01.2015); NECA: od 1.01.2021.',
        'warn': ['Wymagane paliwo ≤0,10% S (lub metoda równoważna)', 'NOx Tier III dla statków zbudowanych od 1.01.2021',
                 'Obszar specjalny MARPOL zał. V – ograniczenia zrzutu odpadków'],
        'sources': [*SRC_MARPOL_SA, SRC_CIRC778, SRC_SOX],
        'geometry_note': GEOM_NOTE + ' Odcinek 5°W przecina estuarium Fal (Kornwalia) – zgodnie z tekstem przepisu.'}, p_ns),
    feat(clean(p_nwew), {
        'id': 'nw-european-waters', 'layer': 'marpol', 'style': 'outline', 'rule': 'annex1', 'optional': True,
        'name': 'Wody Europy Północno-Zachodniej (obszar specjalny zał. I)',
        'type': 'Obszar specjalny MARPOL zał. I (olej)',
        'legal_basis': 'MARPOL zał. I prawidło 1.11.5 (wg MEPC.75(40)). Punkty: 48°27′N na wybrzeżu Francji; 48°27′N 006°25′W; 49°52′N 007°44′W; '
                       '50°30′N 012°W; 56°30′N 012°W; 62°N 003°W; 62°N na wybrzeżu Norwegii; 57°44,8′N na wybrzeżach Danii i Szwecji.',
        'requirements': ['Zakaz zrzutu ładunku olejowego z rejonu ładunkowego zbiornikowców; wody zęzowe z maszynowni tylko ≤15 ppm przez urządzenie filtrujące z alarmem i automatycznym zatrzymaniem.'],
        'effective': 'Od 1.08.1999.',
        'warn': ['Obszar specjalny MARPOL zał. I – zakaz zrzutów olejowych poza ≤15 ppm'],
        'sources': ['https://www.law.cornell.edu/cfr/text/33/151.06', SRC_CIRC778],
        'geometry_note': GEOM_NOTE}, p_nwew),
], {**COMMON, 'title': 'MARPOL: ECA i obszary specjalne',
    'missing': 'Nie uwzględniono nowych ECA: Morze Norweskie (MEPC 83) i Północno-Wschodni Atlantyk (MEPC.407(84), wejście w życie 1.09.2027, SOx od 1.09.2028) – brak otwartych współrzędnych w tej wersji; patrz data/regzones/README.md.'})

# ---------------------------------------------------------------- B: Load Lines
LL_SRC = ['https://www.law.cornell.edu/cfr/text/46/42.30-5', 'https://www.law.cornell.edu/cfr/text/46/42.30-30',
          'https://www.law.cornell.edu/cfr/text/46/42.30-35',
          'https://www.imo.org/en/About/Conventions/Pages/International-Convention-on-Load-Lines.aspx']
LL_NOTE = 'Tekst ICLL 1966, zał. II (strefy, obszary i okresy sezonowe) – cytowany za 46 CFR 42.30 (tekst publiczny USA, odpowiada konwencji).'
write('loadlines.geojson', [
    feat(clean(p_baltic), {
        'id': 'll-baltic', 'layer': 'loadline', 'style': 'fill', 'rule': 'll_baltic',
        'name': 'Morze Bałtyckie (do równoleżnika Skaw)',
        'type': 'Strefa letnia; dla statków o długości ≤100 m – zimowy obszar sezonowy',
        'legal_basis': 'ICLL 1966 zał. II, morza zamknięte – Morze Bałtyckie (46 CFR 42.30-30). ' + LL_NOTE,
        'requirements': ['Statki >100 m: linia letnia przez cały rok. Statki ≤100 m: linia zimowa 1.11–31.03, letnia 1.04–31.10.'],
        'seasons': {'gt100': [{'from': '01-01', 'to': '12-31', 'line': 'S'}],
                    'le100': [{'from': '11-01', 'to': '03-31', 'line': 'W'}, {'from': '04-01', 'to': '10-31', 'line': 'S'}]},
        'effective': 'Zima: 1 listopada – 31 marca; lato: 1 kwietnia – 31 października (dla statków ≤100 m).',
        'sources': LL_SRC, 'geometry_note': GEOM_NOTE}, p_baltic),
    feat(clean(p_z2), {
        'id': 'll-zone2', 'layer': 'loadline', 'style': 'fill', 'rule': 'll_zone2',
        'name': 'Północnoatlantycka zimowa strefa sezonowa II',
        'type': 'Zimowa strefa sezonowa (obejmuje m.in. Morze Północne, Skagerrak, La Manche)',
        'legal_basis': 'ICLL 1966 zał. II, strefa II: od 68°30′W/wybrzeże USA … 36°N … 25°W … przylądek Toriñana; bez strefy I i bez Bałtyku do równoleżnika Skaw '
                       '(46 CFR 42.30-5(a)(2)). ' + LL_NOTE,
        'requirements': ['Linia zimowa 1.11–31.03, letnia 1.04–31.10.'],
        'seasons': {'all': [{'from': '11-01', 'to': '03-31', 'line': 'W'}, {'from': '04-01', 'to': '10-31', 'line': 'S'}]},
        'effective': 'Zima: 1 listopada – 31 marca; lato: 1 kwietnia – 31 października.',
        'sources': LL_SRC, 'geometry_note': GEOM_NOTE + ' Zakres ograniczony do obszaru mapy (46–68°N, 20°W–31°E).'}, p_z2),
    feat(clean(p_z1), {
        'id': 'll-zone1', 'layer': 'loadline', 'style': 'fill', 'rule': 'll_zone1',
        'name': 'Północnoatlantycka zimowa strefa sezonowa I',
        'type': 'Zimowa strefa sezonowa; dla statków ≤100 m – obszar Winter North Atlantic (WNA)',
        'legal_basis': 'ICLL 1966 zał. II, strefa I: 50°W od Grenlandii do 45°N, 45°N do 15°W, 15°W do 60°N, 60°N do południka Greenwich i dalej nim na północ '
                       '(46 CFR 42.30-5(a)(1)); linia WNA: 46 CFR 42.30-35. ' + LL_NOTE,
        'requirements': ['Linia zimowa 16.10–15.04, letnia 16.04–15.10. Statki ≤100 m w okresie zimowym: linia zimowa północnoatlantycka (WNA).'],
        'seasons': {'gt100': [{'from': '10-16', 'to': '04-15', 'line': 'W'}, {'from': '04-16', 'to': '10-15', 'line': 'S'}],
                    'le100': [{'from': '10-16', 'to': '04-15', 'line': 'WNA'}, {'from': '04-16', 'to': '10-15', 'line': 'S'}]},
        'effective': 'Zima: 16 października – 15 kwietnia; lato: 16 kwietnia – 15 października.',
        'sources': LL_SRC, 'geometry_note': GEOM_NOTE + ' Zakres ograniczony do obszaru mapy; wyspy Szetlandzkie traktuje się jako leżące na granicy (42.30-35).'}, p_z1),
], {**COMMON, 'title': 'Linie ładunkowe: strefy i obszary sezonowe'})

# ---------------------------------------------------------------- C: BWM
BWM_SRC = ['https://www.imo.org/en/ourwork/environment/pages/bwmconventionandguidelines.aspx',
           'https://www.dma.dk/guides/guidance-on-exchange-and-treatment-of-ballast-water']
D2 = ('Uwaga: od 8.09.2024 wszystkie statki objęte konwencją BWM muszą spełniać standard D-2 (oczyszczanie); '
      'wymiana wód balastowych (D-1) jako samodzielna metoda jest wygaszona (wg Duńskiego Urzędu Morskiego). '
      'Kryteria B-4 mogą nadal mieć znaczenie np. dla wymiany połączonej z oczyszczaniem lub środków awaryjnych – sprawdź u administracji.')
BWM_NOTE = ('Wyliczone z danych Natural Earth 1:10m (linia brzegowa z wyspami, izobata 200 m), odległość liczona w odwzorowaniu LAEA Europe (EPSG:3035). '
            '„Najbliższy ląd” przyjęto jako linię brzegową; jeśli liczyć od linii podstawowych, obszar będzie mniejszy. Dokładność rzędu kilku Mm.')
write('bwm.geojson', [
    feat(clean(bwm200), {
        'id': 'bwm-b41-200', 'layer': 'bwm', 'style': 'fill', 'rule': 'bwm_200',
        'name': 'Wymiana możliwa: ≥200 Mm od lądu i ≥200 m głębokości',
        'type': 'Spełnia kryteria BWM prawidło B-4.1.1',
        'legal_basis': 'Konwencja BWM 2004, prawidło B-4.1.1: wymiana co najmniej 200 Mm od najbliższego lądu, na głębokości co najmniej 200 m.',
        'requirements': ['Pierwszeństwo wymiany w tym obszarze.', D2],
        'effective': 'Konwencja w mocy od 8.09.2017; D-2 dla wszystkich statków od 8.09.2024.',
        'warn': ['Kryteria wymiany BWM B-4.1.1 spełnione (≥200 Mm, ≥200 m)'],
        'sources': BWM_SRC, 'geometry_note': BWM_NOTE}),
    feat(clean(bwm50), {
        'id': 'bwm-b41-50', 'layer': 'bwm', 'style': 'fill', 'rule': 'bwm_50',
        'name': 'Wymiana warunkowo: ≥50 Mm od lądu i ≥200 m głębokości',
        'type': 'Spełnia kryteria BWM prawidło B-4.1.2 (gdy B-4.1.1 niemożliwe)',
        'legal_basis': 'Konwencja BWM 2004, prawidło B-4.1.2: gdy wymiana wg B-4.1.1 nie jest możliwa – co najmniej 50 Mm od najbliższego lądu, na głębokości co najmniej 200 m.',
        'requirements': ['Tylko gdy wymiana ≥200 Mm od lądu nie jest możliwa. Statek nie musi zbaczać z trasy (B-4.4).', D2],
        'effective': 'Konwencja w mocy od 8.09.2017; D-2 dla wszystkich statków od 8.09.2024.',
        'warn': ['Kryteria wymiany BWM B-4.1.2 spełnione (≥50 Mm, ≥200 m)'],
        'sources': BWM_SRC, 'geometry_note': BWM_NOTE}),
    feat(clean(p_baltic), {
        'id': 'bwm-baltic-no', 'layer': 'bwm', 'style': 'hatch', 'rule': 'bwm_no',
        'name': 'Morze Bałtyckie – wymiana niemożliwa / niezalecana',
        'type': 'Brak obszarów spełniających B-4.1; HELCOM: wymiana nie jest odpowiednią opcją na Bałtyku',
        'legal_basis': 'Konwencja BWM prawidło B-4.1 (kryteria nie do spełnienia ze względu na głębokość i odległość); HELCOM Guide to Alien Species and Ballast Water Management in the Baltic Sea (2014), s. 22. '
                       'Granica obszaru HELCOM: równoleżnik Skaw (57°44,43′N); na mapie użyto granicy MARPOL 57°44,8′N.',
        'requirements': ['Na Bałtyku nie ma obszarów spełniających kryteria wymiany; statki opuszczające Bałtyk – wymiana dopiero na otwartym Atlantyku (wytyczne HELCOM/OSPAR, dobrowolne i przejściowe).', D2],
        'effective': 'Wytyczne HELCOM/OSPAR od 2008 (dobrowolne, do czasu obowiązku D-2).',
        'warn': ['Wymiana wód balastowych niemożliwa / niezalecana (Bałtyk)'],
        'sources': ['https://helcom.fi/wp-content/uploads/2019/08/HELCOM-Guide-to-Alien-Species-and-Ballast-Water-Management-in-the-Baltic-Sea.pdf', *BWM_SRC],
        'geometry_note': GEOM_NOTE}, p_baltic),
], {**COMMON, 'title': 'BWM: wymiana wód balastowych',
    'missing': 'Obszary wymiany na Morzu Północnym (BWM.2/Circ.56, 2015; współrzędne w aneksie 3) nie zostały dodane – brak dostępu do pliku źródłowego w tej sesji. '
               'Wg Duńskiego Urzędu Morskiego od 8.09.2024 wymiana na Morzu Północnym nie jest już dozwolona. Szablon: data/regzones/bwm_north_sea_circ56.geojson.'})

# Empty templates for data that could not be sourced
for name, title, src in [
    ('bwm_north_sea_circ56.geojson', 'BWM.2/Circ.56 – obszary wymiany na Morzu Północnym (do uzupełnienia)',
     'IMO BWM.2/Circ.56 (13.07.2015), aneks 3; kopia: https://www.hbh.bremen.de/sixcms/media.php/13/North-Sea-Ballast-Water-Exchange-Areas.pdf'),
    ('marpol_new_ecas.geojson', 'Nowe ECA: Morze Norweskie i Północno-Wschodni Atlantyk (do uzupełnienia)',
     'MEPC 83 (Morze Norweskie), MEPC.407(84) (Płn.-Wsch. Atlantyk) – współrzędne z aneksów rezolucji')]:
    p = OUT / name
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': {**COMMON, 'title': title, 'source': src,
        'status': 'PUSTY – uzupełnij wyłącznie współrzędnymi z oficjalnego źródła'}, 'features': []}, ensure_ascii=False, indent=1) + '\n')
