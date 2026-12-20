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
# --- MARPOL Annex V distance bands, from Natural Earth coastline (finer land for small distances)
land_fine = transform(fwd, land_ext.intersection(box(BBOX[0] - 4, BBOX[1] - 2, BBOX[2] + 2, BBOX[3] + 2)).simplify(0.002))
def far_fine(nm):
    return bb.difference(transform(inv, land_fine.buffer(nm * NM, 16)))
g3, g12, g100 = far_fine(3), far_fine(12), far_from_land(100)
band_3_12, band_12_100 = g3.difference(g12), g12.difference(g100)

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

def bi(key, pl, en):
    """Bilingual property pair: key_pl / key_en."""
    return {key + '_pl': pl, key + '_en': en}

GEOM_NOTE = bi('geometry_note',
    'Granica morska według tekstu przepisu; linia brzegowa i zamknięcia przez ląd: Natural Earth 1:10m (domena publiczna), '
    'uproszczone o ok. 0,5–0,9 km. Geometria przybliżona (tools/build_regzones.py).',
    'Sea boundary as described in the regulation; coastline and closing lines over land: Natural Earth 1:10m (public domain), '
    'simplified by about 0.5–0.9 km. Approximate geometry (tools/build_regzones.py).')
DIST_NOTE = bi('geometry_note',
    'Wyliczone z linii brzegowej Natural Earth 1:10m (z wyspami); odległość w odwzorowaniu LAEA Europe (EPSG:3035). '
    'Przepisy liczą „najbliższy ląd” od linii podstawowych, więc rzeczywista odległość od lądu może być mniejsza. Dokładność rzędu 1–3 km.',
    'Computed from the Natural Earth 1:10m coastline (with islands); distance in LAEA Europe (EPSG:3035). '
    'The regulations measure "nearest land" from the baseline, so the legal distance can be smaller. Accuracy about 1–3 km.')
SRC_CIRC778 = 'https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf'
SRC_SA = ['https://www.law.cornell.edu/cfr/text/33/151.06', SRC_CIRC778]
SRC_SOX = 'https://www.imo.org/en/ourwork/environment/pages/sulphur-oxides-(sox)-%E2%80%93-regulation-14.aspx'
SRC_GARB = ['https://wwwcdn.imo.org/localresources/en/OurWork/Environment/Documents/Simplified%20overview%20of%20the%20discharge%20provisions%20of%20the%20revised%20MARPOL%20Annex%20V.pdf',
            'https://english.ilent.nl/binaries/ilt-eng/documenten/publications/2015/03/04/summary-of-restrictions-to-discharge-of-garbage-under-marpol-annex-v/Summary+of+restrictions+to+discharge+of+garbage+into+the+sea+under+MARPOL+Annex+V.pdf']
BALTIC_DEF = bi('boundary',
    'Morze Bałtyckie właściwe z Zatoką Botnicką, Zatoką Fińską i wejściem do Morza Bałtyckiego do równoleżnika Skaw w Skagerraku (57°44,8′N).',
    'The Baltic Sea proper with the Gulf of Bothnia, the Gulf of Finland and the entrance to the Baltic Sea bounded by the parallel of the Skaw in the Skagerrak at 57°44.8′N.')
NS_DEF = bi('boundary',
    'Morze Północne na południe od 62°N i na wschód od 4°W; Skagerrak do 57°44,8′N na wschód od Skaw; kanał La Manche z podejściami na wschód od 5°W i na północ od 48°30′N.',
    'The North Sea southwards of 62°N and eastwards of 4°W; the Skagerrak, southern limit east of the Skaw at 57°44.8′N; the English Channel and its approaches eastwards of 5°W and northwards of 48°30′N.')
NWEW_DEF = bi('boundary',
    'Punkty: 48°27′N na wybrzeżu Francji; 48°27′N 006°25′W; 49°52′N 007°44′W; 50°30′N 012°W; 56°30′N 012°W; 62°N 003°W; 62°N na wybrzeżu Norwegii; 57°44,8′N na wybrzeżach Danii i Szwecji.',
    'Points: 48°27′N on the French coast; 48°27′N 006°25′W; 49°52′N 007°44′W; 50°30′N 012°W; 56°30′N 012°W; 62°N 003°W; 62°N on the Norwegian coast; 57°44.8′N on the Danish and Swedish coasts.')

def write(path, features, meta):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': meta, 'features': features}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(path, round(p.stat().st_size / 1024), 'KB')

COMMON = {'generator': 'tools/build_regzones.py', 'stage': 1, 'region': 'baltic-north-sea', 'extent': BBOX,
          **bi('disclaimer', 'Mapa ma charakter informacyjny i nie zastępuje oficjalnych map, publikacji nautycznych ani przepisów.',
               'The map is for information only and does not replace official charts, nautical publications or regulations.'),
          'license': 'Natural Earth (public domain) + boundaries from IMO convention texts; texts: own summary with sources per feature.'}
S1 = 'stage1/'

# ---------------------------------------------------------------- A: ECA (MARPOL Annex VI)
ECA_REQ = bi('requirements',
    ['SOx i PM: paliwo o zawartości siarki ≤0,10% m/m (prawidło 14.4.3, od 1.01.2015) albo metoda równoważna, np. płuczka spalin (prawidło 4).',
     'NOx: silniki statków zbudowanych od 1.01.2021 muszą spełniać Tier III (prawidło 13.5).'],
    ['SOx and PM: fuel oil sulphur content ≤0.10% m/m (regulation 14.4.3, since 1 Jan 2015) or an equivalent method such as an exhaust gas cleaning system (regulation 4).',
     'NOx: engines of ships constructed on or after 1 Jan 2021 must meet Tier III (regulation 13.5).'])
ECA_WARN = bi('warn', ['Wymagane paliwo ≤0,10% S (lub metoda równoważna)', 'NOx Tier III dla statków zbudowanych od 1.01.2021'],
              ['Fuel ≤0.10% S required (or equivalent method)', 'NOx Tier III for ships constructed on or after 1 Jan 2021'])
write(S1 + 'eca.geojson', [
    feat(clean(p_baltic), {'id': 'eca-baltic', 'layer': 'eca', 'style': 'fill', 'rule': 'eca', 'pollutants': ['SOx', 'PM', 'NOx'],
        'in_effect': {'SOx': '2006-05-19', 'NOx': '2021-01-01'},
        **bi('name', 'ECA Morza Bałtyckiego', 'Baltic Sea ECA'),
        **bi('type', 'Obszar kontroli emisji: SOx i PM (SECA), NOx (NECA)', 'Emission control area: SOx and PM, NOx'),
        **bi('legal_basis', 'MARPOL zał. VI, prawidła 13.6 i 14.3; obszar Morza Bałtyckiego jak w zał. I.', 'MARPOL Annex VI, regulations 13.6 and 14.3; Baltic Sea area as defined in Annex I.'),
        **BALTIC_DEF, **ECA_REQ, **ECA_WARN,
        **bi('effective', 'SOx: od 19.05.2006 (0,10% S od 1.01.2015); NOx: od 1.01.2021 (MEPC.286(71)).', 'SOx: since 19 May 2006 (0.10% S since 1 Jan 2015); NOx: since 1 Jan 2021 (MEPC.286(71)).'),
        'sources': [SRC_CIRC778, SRC_SOX, SRC_SA[0]], **GEOM_NOTE}, p_baltic),
    feat(clean(p_ns), {'id': 'eca-north-sea', 'layer': 'eca', 'style': 'fill', 'rule': 'eca', 'pollutants': ['SOx', 'PM', 'NOx'],
        'in_effect': {'SOx': '2007-11-22', 'NOx': '2021-01-01'},
        **bi('name', 'ECA Morza Północnego', 'North Sea ECA'),
        **bi('type', 'Obszar kontroli emisji: SOx i PM (SECA), NOx (NECA)', 'Emission control area: SOx and PM, NOx'),
        **bi('legal_basis', 'MARPOL zał. VI, prawidła 13.6 i 14.3; obszar Morza Północnego jak w zał. V; MEPC.132(53), MEPC.286(71).',
             'MARPOL Annex VI, regulations 13.6 and 14.3; North Sea area as defined in Annex V; MEPC.132(53), MEPC.286(71).'),
        **NS_DEF, **ECA_REQ, **ECA_WARN,
        **bi('effective', 'SOx: od 22.11.2007 (0,10% S od 1.01.2015); NOx: od 1.01.2021.', 'SOx: since 22 Nov 2007 (0.10% S since 1 Jan 2015); NOx: since 1 Jan 2021.'),
        'sources': [SRC_CIRC778, SRC_SOX, SRC_SA[0]], **GEOM_NOTE}, p_ns),
], {**COMMON, **bi('title', 'MARPOL zał. VI: obszary kontroli emisji (ECA)', 'MARPOL Annex VI: emission control areas (ECA)')})

# ---------------------------------------------------------------- B: Special areas (one feature per annex)
A1_REQ = bi('requirements', ['Zakaz zrzutu ładunku olejowego z rejonu ładunkowego zbiornikowców; wody zęzowe z maszynowni tylko ≤15 ppm przez urządzenie filtrujące z alarmem i automatycznym zatrzymaniem.'],
            ['No discharge of oil from the cargo area of oil tankers; machinery space bilge water only at ≤15 ppm through filtering equipment with alarm and automatic stopping device.'])
A1_UNC = bi('uncertain', 'Numery prawideł zał. I (15 i 34) podano według najlepszej wiedzy – do weryfikacji w tekście konwencji.',
            'Annex I regulation numbers (15 and 34) given to the best of knowledge – verify against the convention text.')
A5_REQ = bi('requirements', ['Zrzut odpadków zakazany z wyjątkiem rozdrobnionych odpadów żywnościowych (>12 Mm od lądu, statek w drodze) oraz – na warunkach prawidła 6.1.2 – niektórych wód z mycia ładowni. Szczegóły w warstwie E.'],
            ['Garbage discharge prohibited except comminuted food waste (>12 NM from land, ship en route) and, under regulation 6.1.2 conditions, some hold wash water. Details in layer E.'])
def sa(id_, annex, geom, calc, name_pl, name_en, basis_pl, basis_en, eff_pl, eff_en, req, defn, src, extra=None):
    return feat(clean(geom), {'id': id_, 'layer': 'special', 'annex': annex, 'style': 'outline' if annex == 'I' and id_ == 'sa-nwew-1' else 'fill', 'rule': 'sa' + annex,
        **bi('name', name_pl, name_en), **bi('type', f'Obszar specjalny MARPOL, zał. {annex}', f'MARPOL special area, Annex {annex}'),
        **bi('legal_basis', basis_pl, basis_en), **defn, **req, **bi('effective', eff_pl, eff_en),
        **bi('warn', [f'Obszar specjalny MARPOL zał. {annex}'], [f'MARPOL Annex {annex} special area']),
        'sources': src, **GEOM_NOTE, **(extra or {})}, calc)
write(S1 + 'special_areas.geojson', [
    sa('sa-baltic-1', 'I', p_baltic, p_baltic, 'Morze Bałtyckie – obszar specjalny zał. I (olej)', 'Baltic Sea – Annex I special area (oil)',
       'MARPOL zał. I, prawidło 1.11.2.', 'MARPOL Annex I, regulation 1.11.2.', 'Od 2.10.1983.', 'Since 2 Oct 1983.', A1_REQ, BALTIC_DEF, SRC_SA, A1_UNC),
    sa('sa-baltic-4', 'IV', p_baltic, p_baltic, 'Morze Bałtyckie – obszar specjalny zał. IV (ścieki)', 'Baltic Sea – Annex IV special area (sewage)',
       'MARPOL zał. IV, prawidło 11.3; MEPC.200(62), MEPC.275(69).', 'MARPOL Annex IV, regulation 11.3; MEPC.200(62), MEPC.275(69).',
       'Nowe statki pasażerskie od 1.06.2019; istniejące od 1.06.2021; istniejące na trasach bezpośrednich spoza obszaru lub do portów na wschód od 28°10′E od 1.06.2023.',
       'New passenger ships from 1 Jun 2019; existing ones from 1 Jun 2021; existing ones on direct routes to/from ports outside the area or east of 28°10′E from 1 Jun 2023.',
       bi('requirements', ['Statki pasażerskie: zakaz zrzutu ścieków, chyba że przez zatwierdzoną oczyszczalnię spełniającą normy azotu i fosforu. Inne statki: zasady ogólne zał. IV.'],
          ['Passenger ships: no sewage discharge unless through an approved treatment plant meeting nitrogen and phosphorus standards. Other ships: general Annex IV rules.']),
       BALTIC_DEF, [SRC_CIRC778], bi('uncertain', 'Numer prawidła (11.3) do weryfikacji w tekście konwencji.', 'Regulation number (11.3) to be verified against the convention text.')),
    sa('sa-baltic-5', 'V', p_baltic, p_baltic, 'Morze Bałtyckie – obszar specjalny zał. V (odpady)', 'Baltic Sea – Annex V special area (garbage)',
       'MARPOL zał. V, prawidła 1 i 6; MEPC.31(26).', 'MARPOL Annex V, regulations 1 and 6; MEPC.31(26).', 'Od 1.10.1989.', 'Since 1 Oct 1989.', A5_REQ, BALTIC_DEF, [SRC_CIRC778, *SRC_GARB]),
    sa('sa-north-sea-5', 'V', p_ns, p_ns, 'Morze Północne – obszar specjalny zał. V (odpady)', 'North Sea – Annex V special area (garbage)',
       'MARPOL zał. V, prawidła 1 i 6; MEPC.36(28), MEPC.37(28).', 'MARPOL Annex V, regulations 1 and 6; MEPC.36(28), MEPC.37(28).', 'Od 18.02.1991.', 'Since 18 Feb 1991.',
       A5_REQ, NS_DEF, [*SRC_SA, *SRC_GARB]),
    sa('sa-nwew-1', 'I', p_nwew, p_nwew, 'Wody Europy Północno-Zachodniej – obszar specjalny zał. I (olej)', 'North West European waters – Annex I special area (oil)',
       'MARPOL zał. I, prawidło 1.11.5; MEPC.75(40).', 'MARPOL Annex I, regulation 1.11.5; MEPC.75(40).', 'Od 1.08.1999.', 'Since 1 Aug 1999.', A1_REQ, NWEW_DEF, SRC_SA, A1_UNC),
], {**COMMON, **bi('title', 'MARPOL: obszary specjalne (zał. I, II, IV, V)', 'MARPOL: special areas (Annexes I, II, IV, V)'),
    **bi('missing', 'Zał. II: jedyny obszar specjalny (Antarktyka) leży poza Etapem 1.', 'Annex II: the only special area (Antarctic) is outside Stage 1.')})

# ---------------------------------------------------------------- C: Load Lines
LL_SRC = ['https://www.law.cornell.edu/cfr/text/46/42.30-5', 'https://www.law.cornell.edu/cfr/text/46/42.30-30', 'https://www.law.cornell.edu/cfr/text/46/42.30-35']
LL_NOTE = bi('uncertain', 'Tekst Międzynarodowej konwencji o liniach ładunkowych, 1966, zał. II cytowany za 46 CFR 42.30 (tekst publiczny USA odpowiadający konwencji).',
             'Text of the International Convention on Load Lines, 1966, Annex II quoted from 46 CFR 42.30 (US public text mirroring the convention).')
write(S1 + 'loadlines.geojson', [
    feat(clean(p_baltic), {'id': 'll-baltic', 'layer': 'loadline', 'style': 'fill', 'rule': 'll',
        **bi('name', 'Morze Bałtyckie (do równoleżnika Skaw)', 'Baltic Sea (bounded by the parallel of the Skaw)'),
        **bi('type', 'Strefa letnia; dla statków o długości ≤100 m – zimowy obszar sezonowy', 'Summer zone; for ships of 100 m and under – winter seasonal area'),
        **bi('legal_basis', 'ICLL 1966, zał. II, morza zamknięte – Morze Bałtyckie (46 CFR 42.30-30).', 'ICLL 1966, Annex II, enclosed seas – Baltic Sea (46 CFR 42.30-30).'),
        **bi('requirements', ['Statki >100 m: linia letnia przez cały rok. Statki ≤100 m: linia zimowa 1.11–31.03, letnia 1.04–31.10.'],
             ['Ships >100 m: summer load line all year. Ships ≤100 m: winter 1 Nov–31 Mar, summer 1 Apr–31 Oct.']),
        'seasons': {'gt100': [{'from': '01-01', 'to': '12-31', 'line': 'S'}],
                    'le100': [{'from': '11-01', 'to': '03-31', 'line': 'W'}, {'from': '04-01', 'to': '10-31', 'line': 'S'}]},
        **bi('effective', 'Okresy sezonowe (≤100 m): zima 1.11–31.03, lato 1.04–31.10.', 'Seasonal periods (≤100 m): winter 1 Nov–31 Mar, summer 1 Apr–31 Oct.'),
        'sources': LL_SRC, **LL_NOTE, **GEOM_NOTE}, p_baltic),
    feat(clean(p_z2), {'id': 'll-zone2', 'layer': 'loadline', 'style': 'fill', 'rule': 'll',
        **bi('name', 'Północnoatlantycka zimowa strefa sezonowa II', 'North Atlantic Winter Seasonal Zone II'),
        **bi('type', 'Zimowa strefa sezonowa (m.in. Morze Północne, Skagerrak, La Manche)', 'Winter seasonal zone (incl. North Sea, Skagerrak, English Channel)'),
        **bi('legal_basis', 'ICLL 1966, zał. II, strefa II (46 CFR 42.30-5(a)(2)): 68°30′W … 36°N … 25°W … przylądek Toriñana; bez strefy I i Bałtyku.',
             'ICLL 1966, Annex II, Zone II (46 CFR 42.30-5(a)(2)): 68°30′W … 36°N … 25°W … Cape Toriñana; excluding Zone I and the Baltic.'),
        **bi('requirements', ['Linia zimowa 1.11–31.03, letnia 1.04–31.10.'], ['Winter load line 1 Nov–31 Mar, summer 1 Apr–31 Oct.']),
        'seasons': {'all': [{'from': '11-01', 'to': '03-31', 'line': 'W'}, {'from': '04-01', 'to': '10-31', 'line': 'S'}]},
        **bi('effective', 'Zima 1.11–31.03; lato 1.04–31.10.', 'Winter 1 Nov–31 Mar; summer 1 Apr–31 Oct.'),
        'sources': LL_SRC, **LL_NOTE, **GEOM_NOTE}, p_z2),
    feat(clean(p_z1), {'id': 'll-zone1', 'layer': 'loadline', 'style': 'fill', 'rule': 'll',
        **bi('name', 'Północnoatlantycka zimowa strefa sezonowa I', 'North Atlantic Winter Seasonal Zone I'),
        **bi('type', 'Zimowa strefa sezonowa; statki ≤100 m – obszar linii WNA', 'Winter seasonal zone; ships ≤100 m – Winter North Atlantic area'),
        **bi('legal_basis', 'ICLL 1966, zał. II, strefa I (46 CFR 42.30-5(a)(1)); linia WNA: 46 CFR 42.30-35.', 'ICLL 1966, Annex II, Zone I (46 CFR 42.30-5(a)(1)); WNA load line: 46 CFR 42.30-35.'),
        **bi('requirements', ['Linia zimowa 16.10–15.04, letnia 16.04–15.10. Statki ≤100 m zimą: linia zimowa północnoatlantycka (WNA).'],
             ['Winter load line 16 Oct–15 Apr, summer 16 Apr–15 Oct. Ships ≤100 m in winter: Winter North Atlantic (WNA) load line.']),
        'seasons': {'gt100': [{'from': '10-16', 'to': '04-15', 'line': 'W'}, {'from': '04-16', 'to': '10-15', 'line': 'S'}],
                    'le100': [{'from': '10-16', 'to': '04-15', 'line': 'WNA'}, {'from': '04-16', 'to': '10-15', 'line': 'S'}]},
        **bi('effective', 'Zima 16.10–15.04; lato 16.04–15.10.', 'Winter 16 Oct–15 Apr; summer 16 Apr–15 Oct.'),
        'sources': LL_SRC, **LL_NOTE, **GEOM_NOTE}, p_z1),
], {**COMMON, **bi('title', 'Linie ładunkowe: strefy i obszary sezonowe', 'Load lines: zones and seasonal areas'),
    **bi('missing', 'W zasięgu Etapu 1 nie ma stref tropikalnych ani letnich poza Bałtykiem.', 'Stage 1 extent contains no tropical zones and no summer zones other than the Baltic.')})

# ---------------------------------------------------------------- D: BWM
BWM_SRC = ['https://www.imo.org/en/ourwork/environment/pages/bwmconventionandguidelines.aspx', 'https://www.dma.dk/guides/guidance-on-exchange-and-treatment-of-ballast-water']
D2 = bi('d2', 'Od 8.09.2024 wszystkie statki objęte konwencją BWM muszą spełniać standard D-2; sama wymiana (D-1) jest wygaszona (Duński Urząd Morski). Kryteria B-4 mogą mieć znaczenie np. przy środkach awaryjnych – sprawdź u administracji.',
          'Since 8 Sep 2024 all ships under the BWM Convention must meet the D-2 standard; exchange alone (D-1) is phased out (Danish Maritime Authority). B-4 criteria may still matter e.g. for contingency measures – check with the administration.')
def bwm(id_, geom, calc, style, rule, name, typ, basis, req, eff, warn, src, note):
    return feat(clean(geom), {'id': id_, 'layer': 'bwm', 'style': style, 'rule': rule, **bi('name', *name), **bi('type', *typ), **bi('legal_basis', *basis),
        **bi('requirements', [req[0], D2['d2_pl']], [req[1], D2['d2_en']]), **bi('effective', *eff), **bi('warn', [warn[0]], [warn[1]]), 'sources': src, **note}, calc)
write(S1 + 'bwm.geojson', [
    bwm('bwm-b41-200', bwm200, None, 'fill', 'bwm_200', ('Wymiana możliwa: ≥200 Mm od lądu i ≥200 m głębokości', 'Exchange possible: ≥200 NM from land and ≥200 m depth'),
        ('Spełnia kryteria prawidła B-4.1.1 konwencji BWM', 'Meets BWM Convention regulation B-4.1.1 criteria'),
        ('Konwencja BWM 2004, prawidło B-4.1.1.', 'BWM Convention 2004, regulation B-4.1.1.'),
        ('Preferowany obszar wymiany.', 'Preferred exchange area.'), ('Konwencja w mocy od 8.09.2017.', 'Convention in force since 8 Sep 2017.'),
        ('Kryteria wymiany BWM B-4.1.1 spełnione', 'BWM exchange criteria B-4.1.1 met'), BWM_SRC, DIST_NOTE),
    bwm('bwm-b41-50', bwm50, None, 'fill', 'bwm_50', ('Wymiana warunkowo: ≥50 Mm od lądu i ≥200 m głębokości', 'Exchange conditional: ≥50 NM from land and ≥200 m depth'),
        ('Spełnia kryteria prawidła B-4.1.2 (gdy B-4.1.1 niemożliwe)', 'Meets regulation B-4.1.2 criteria (when B-4.1.1 is not possible)'),
        ('Konwencja BWM 2004, prawidło B-4.1.2; statek nie musi zbaczać z trasy (B-4.4).', 'BWM Convention 2004, regulation B-4.1.2; no deviation from the intended voyage required (B-4.4).'),
        ('Tylko gdy wymiana ≥200 Mm od lądu nie jest możliwa.', 'Only when exchange ≥200 NM from land is not possible.'), ('Konwencja w mocy od 8.09.2017.', 'Convention in force since 8 Sep 2017.'),
        ('Kryteria wymiany BWM B-4.1.2 spełnione', 'BWM exchange criteria B-4.1.2 met'), BWM_SRC, DIST_NOTE),
    bwm('bwm-baltic-no', p_baltic, p_baltic, 'hatch', 'bwm_no', ('Morze Bałtyckie – wymiana niemożliwa / niezalecana', 'Baltic Sea – exchange not possible / not recommended'),
        ('Brak obszarów spełniających B-4.1; HELCOM: wymiana nie jest odpowiednią opcją na Bałtyku', 'No areas meet B-4.1; HELCOM: exchange is not a suitable option in the Baltic'),
        ('Konwencja BWM, prawidło B-4.1; HELCOM Guide to Alien Species and Ballast Water Management in the Baltic Sea (2014), s. 22. Granica HELCOM: 57°44,43′N; na mapie 57°44,8′N.',
         'BWM Convention, regulation B-4.1; HELCOM Guide to Alien Species and Ballast Water Management in the Baltic Sea (2014), p. 22. HELCOM limit: 57°44.43′N; map uses 57°44.8′N.'),
        ('Na Bałtyku nie ma obszarów spełniających kryteria wymiany; przy wyjściu z Bałtyku wymiana dopiero na otwartym Atlantyku (wytyczne HELCOM/OSPAR, dobrowolne).',
         'No area in the Baltic meets the exchange criteria; ships leaving the Baltic exchange only in the open Atlantic (voluntary HELCOM/OSPAR guidance).'),
        ('Wytyczne HELCOM/OSPAR od 2008, do czasu obowiązku D-2.', 'HELCOM/OSPAR guidance since 2008, until D-2 applies.'),
        ('Wymiana wód balastowych niemożliwa / niezalecana (Bałtyk)', 'Ballast water exchange not possible / not recommended (Baltic)'),
        ['https://helcom.fi/wp-content/uploads/2019/08/HELCOM-Guide-to-Alien-Species-and-Ballast-Water-Management-in-the-Baltic-Sea.pdf', *BWM_SRC], GEOM_NOTE),
], {**COMMON, **bi('title', 'BWM: wymiana wód balastowych', 'BWM: ballast water exchange'),
    **bi('missing', 'Obszary wymiany na Morzu Północnym (BWM.2/Circ.56) – brak dostępu do pliku ze współrzędnymi; od 8.09.2024 wymiana tam nie jest dozwolona. Szablon: stage1/bwm_north_sea_circ56.geojson.',
         'North Sea exchange areas (BWM.2/Circ.56) – coordinate file not accessible; since 8 Sep 2024 exchange is no longer permitted there. Template: stage1/bwm_north_sea_circ56.geojson.')})

# ---------------------------------------------------------------- E: Garbage (MARPOL Annex V) distance bands
def gband(id_, geom, band, name, typ):
    return feat(clean(geom), {'id': id_, 'layer': 'garbage', 'style': 'fill', 'rule': 'garb', 'band': band, **bi('name', *name), **bi('type', *typ),
        **bi('legal_basis', 'MARPOL zał. V, prawidła 4 (poza obszarami specjalnymi) i 6 (w obszarach specjalnych). Odległość liczona od najbliższego lądu.',
             'MARPOL Annex V, regulations 4 (outside special areas) and 6 (within special areas). Distance from the nearest land.'),
        **bi('requirements', ['Co wolno usuwać zależy od odległości od lądu i od tego, czy to obszar specjalny zał. V – patrz tabela.'],
             ['What may be discharged depends on the distance from land and on whether this is an Annex V special area – see the table.']),
        **bi('effective', 'Zmieniony zał. V obowiązuje od 1.01.2013 (MEPC.201(62)).', 'Revised Annex V in force since 1 Jan 2013 (MEPC.201(62)).'),
        'sources': SRC_GARB, **DIST_NOTE})
write(S1 + 'garbage.geojson', [
    gband('garb-3-12', band_3_12, 3, ('Odpady: 3–12 Mm od lądu', 'Garbage: 3–12 NM from land'), ('Strefa odległości zał. V', 'Annex V distance band')),
    gband('garb-12-100', band_12_100, 12, ('Odpady: 12–100 Mm od lądu', 'Garbage: 12–100 NM from land'), ('Strefa odległości zał. V', 'Annex V distance band')),
    gband('garb-100', g100, 100, ('Odpady: ≥100 Mm od lądu', 'Garbage: ≥100 NM from land'), ('Strefa odległości zał. V (wytyczne dla zwłok zwierząt)', 'Annex V distance band (guidance for animal carcasses)')),
], {**COMMON, **bi('title', 'MARPOL zał. V: usuwanie odpadów', 'MARPOL Annex V: garbage discharge'),
    **bi('missing', 'Morze w odległości <3 Mm od lądu nie jest zaznaczone (tam zrzut odpadów jest zakazany).', 'Sea within 3 NM of land is not shaded (no garbage discharge there).')})

# ---------------------------------------------------------------- empty templates (stage 1 gaps, stages 2–3)
def template(path, title_pl, title_en, todo_pl, todo_en, src, stage, region):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': {**COMMON, 'stage': stage, 'region': region, **bi('title', title_pl, title_en),
        **bi('todo', todo_pl, todo_en), 'source': src, 'status': 'EMPTY'}, 'features': []}, ensure_ascii=False, indent=1) + '\n')
template('stage1/bwm_north_sea_circ56.geojson', 'BWM.2/Circ.56 – obszary wymiany na Morzu Północnym', 'BWM.2/Circ.56 – North Sea exchange areas',
         'Uzupełnij wyłącznie współrzędnymi z aneksu 3 BWM.2/Circ.56 (obszary historyczne – wymiana niedozwolona od 8.09.2024).',
         'Fill only with coordinates from BWM.2/Circ.56 Annex 3 (historic areas – exchange not permitted since 8 Sep 2024).',
         'IMO BWM.2/Circ.56 (13 Jul 2015), Annex 3', 1, 'baltic-north-sea')
for stage, region, rpl, ren in [(2, 'europe', 'Europa', 'Europe'), (3, 'world', 'świat', 'world')]:
    for layer, lpl, len_ in [('eca', 'ECA', 'ECA'), ('special_areas', 'obszary specjalne', 'special areas'), ('loadlines', 'linie ładunkowe', 'load lines'),
                             ('bwm', 'wymiana balastu', 'ballast exchange'), ('garbage', 'strefy odległości zał. V', 'Annex V distance bands')]:
        template(f'stage{stage}/{layer}.geojson', f'{lpl} – {rpl} (Etap {stage})', f'{len_} – {ren} (Stage {stage})',
                 'Uzupełnij według data/regzones/catalog.json i README (tylko oficjalne źródła).', 'Fill according to data/regzones/catalog.json and README (official sources only).',
                 'see data/regzones/README.md', stage, region)
