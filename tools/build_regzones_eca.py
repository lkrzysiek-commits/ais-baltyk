#!/usr/bin/env python3
"""Builds the ECAs whose limits are lists of coordinates (MARPOL Annex VI Appendix VII, Annex II reg. 13.9.4):

  stage2/eca_atlantic.geojson   Norwegian Sea ECA, North-East Atlantic ECA
  stage3/eca.geojson            North American ECA (Pacific, Atlantic/Gulf of Mexico, Hawaii),
                                United States Caribbean Sea ECA, Canadian Arctic ECA

Coordinates: data/regzones/sources/eca_appendix_vii.json (transcribed from the official texts named there).
Lines between points are geodesics (WGS84), densified every ~10 km.

How each area is closed:
  - Hawaii, US Caribbean: closed polygons of the points ("enclosed by geodesic lines connecting the coordinates").
  - North American Pacific and Atlantic, Canadian Arctic, Norwegian Sea: the points run from coast to coast; the
    area is the water between the line and the coast (the line is a cut through Natural Earth water, both ends
    extended to land; the area is the water part that contains a seed point).
  - North-East Atlantic: ring of the outer limits (points 1–157, then Canadian Arctic points 174→51 and 50→23 as the
    text says) closed over land through Great Britain, France and Spain and along the Trafalgar–Spartel line.
    The construction legs over land are checked to lie on land; the legal legs at sea come from the text
    (62°N 4°W – 58°33.94'N 4°W; 5°W from Cornwall to 48°30'N; 48°30'N to the French coast).

Run: python3 tools/build_regzones_eca.py /path/to/natural-earth-vector
"""
import json, sys, pathlib, math
from shapely.geometry import shape, mapping, Polygon, LineString, Point, box
from shapely.ops import unary_union, nearest_points
from shapely import prepared
from pyproj import Geod

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'regzones'
NE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'natural-earth-vector') / 'geojson'
SRC = json.loads((OUT / 'sources' / 'eca_appendix_vii.json').read_text())
GEOD = Geod(ellps='WGS84')

def load(name):
    g = json.loads((NE / name).read_text())
    return unary_union([shape(f['geometry']) for f in g['features']])

LAND = unary_union([load('ne_10m_land.geojson'), load('ne_10m_minor_islands.geojson')])
LANDP = prepared.prep(LAND)

def P(key, nums=None):
    """(lon, lat) of the listed points, in order."""
    d = {n: (lon, lat) for n, lat, lon in SRC[key]['points']}
    return [d[n] for n in (nums if nums is not None else sorted(d))]

def geodesic(pts, step_km=10):
    out = [pts[0]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dist = GEOD.inv(x0, y0, x1, y1)[2] / 1000
        n = int(dist // step_km)
        if n > 0:
            out += [tuple(p) for p in GEOD.npts(x0, y0, x1, y1, n)]
        out.append((x1, y1))
    return out

def must_be_land(pts, label):
    for x, y in pts:
        if not LANDP.contains(Point(x, y)):
            raise SystemExit(f'{label}: point {x:.4f},{y:.4f} is not on land')

def land_path(pts, label, step=0.05):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        must_be_land([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)], label)

def to_land(p, q, label, d=0.3):
    """Point just on land beyond p (coming from q); else the nearest coast point."""
    l = math.hypot(p[0] - q[0], p[1] - q[1])
    for k in range(1, int(d / 0.005) + 1):
        c = (p[0] + (p[0] - q[0]) / l * k * 0.005, p[1] + (p[1] - q[1]) / l * k * 0.005)
        if LANDP.contains(Point(c)):
            return c
    c = nearest_points(LAND.boundary, Point(p))[0]
    l2 = math.hypot(c.x - p[0], c.y - p[1])
    if l2 > 0.1:
        raise SystemExit(f'{label}: end {p} is {l2:.2f}° from land')
    print(f'  {label}: end joined to the coast {l2 * 111:.1f} km away')
    return (c.x + (c.x - p[0]) / l2 * 0.01, c.y + (c.y - p[1]) / l2 * 0.01)

def coast_cut(line, label):
    return [to_land(line[0], line[1], label + ' start'), *line, to_land(line[-1], line[-2], label + ' end')]

def sea(bbox, cut, seeds, label, outside=()):
    bb = box(*bbox)
    water = bb.difference(LAND).difference(LineString(cut).buffer(2e-5))
    parts = list(getattr(water, 'geoms', [water]))
    main = [p for p in parts if any(p.contains(Point(s)) for s in seeds)]
    if not main:
        raise SystemExit(f'{label}: no seed in water')
    main = unary_union(main)
    for s in seeds:
        assert main.contains(Point(s)), f'{label}: seed {s} not in area'
    for o in outside:
        assert not main.contains(Point(o)), f'{label}: leak at {o}'
    others = unary_union([p for p in parts if not p.intersects(main)])
    calc = main.buffer(0.05, 8).intersection(bb).difference(others)
    return main, calc

def polygon(pts, label, inside=(), outside=()):
    poly = Polygon(geodesic(pts)).buffer(0)
    for s in inside:
        assert poly.contains(Point(s)), f'{label}: {s} should be inside'
    for o in outside:
        assert not poly.contains(Point(o)), f'{label}: {o} should be outside'
    return poly.difference(LAND), poly

def clean(g, tol=0.01):
    g = g.difference(LAND).simplify(tol, preserve_topology=True).buffer(0)
    polys = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.0005]
    return unary_union(polys)

def rnd(c, k=4):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(c[0], k), round(c[1], k)]
    return [rnd(x, k) for x in c]

def bi(key, pl, en):
    return {key + '_pl': pl, key + '_en': en}

def feat(geom, calc, props):
    g = mapping(clean(geom))
    c = mapping(calc.simplify(0.003, preserve_topology=True).buffer(0))
    return {'type': 'Feature', 'properties': {**props, 'calc': rnd(c['coordinates'])},
            'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}}

def write(path, features, meta):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': meta, 'features': features}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(path, round(p.stat().st_size / 1024), 'KB')

GEOM_NOTE = bi('geometry_note',
    'Granica zewnętrzna: współrzędne z dodatku VII zał. VI (data/regzones/sources/eca_appendix_vii.json), linie geodezyjne WGS84. '
    'Linia brzegowa: Natural Earth 1:10m (domena publiczna), uproszczona o ok. 1 km. Geometria przybliżona (tools/build_regzones_eca.py).',
    'Outer limit: coordinates from Annex VI Appendix VII (data/regzones/sources/eca_appendix_vii.json), WGS84 geodesic lines. '
    'Coastline: Natural Earth 1:10m (public domain), simplified by about 1 km. Approximate geometry (tools/build_regzones_eca.py).')
DISC = bi('disclaimer', 'Mapa ma charakter informacyjny i nie zastępuje oficjalnych map, publikacji nautycznych ani przepisów.',
          'The map is for information only and does not replace official charts, nautical publications or regulations.')
SRC_CIRC778 = 'https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf'
SRC_SOX = 'https://www.imo.org/en/ourwork/environment/pages/sulphur-oxides-(sox)-%E2%80%93-regulation-14.aspx'
SRC_IE1 = 'https://www.irishstatutebook.ie/eli/2011/si/383/made/en/html'
SRC_IE2 = 'https://www.irishstatutebook.ie/eli/2013/si/35/made/en/html'
SRC_190 = 'https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.190%2860%29.pdf'
SRC_202 = 'https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.202%2862%29.pdf'
SRC_392 = 'https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.392(82).pdf'
SRC_407 = 'https://ltsa.lrv.lt/public/canonical/1787556830/2290/MEPC.407(84).pdf'
SRC_315 = 'https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.315(74).pdf'
SOX_REQ = ('SOx i PM: paliwo o zawartości siarki ≤0,10% m/m (prawidło 14.4) albo metoda równoważna (prawidło 4).',
           'SOx and PM: fuel oil sulphur content ≤0.10% m/m (regulation 14.4) or an equivalent method (regulation 4).')
WARN_SOX = (['Wymagane paliwo ≤0,10% S (lub metoda równoważna)'], ['Fuel ≤0.10% S required (or equivalent method)'])

def eca(id_, geom, calc, name, basis, boundary, nox, eff, src, frm=None, extra=None):
    req = [SOX_REQ[0], nox[0]], [SOX_REQ[1], nox[1]]
    warn = (WARN_SOX[0] + [nox[2]], WARN_SOX[1] + [nox[3]]) if len(nox) > 2 else WARN_SOX
    p = {'id': id_, 'layer': 'eca', 'style': 'fill', 'rule': 'eca', 'pollutants': ['SOx', 'PM', 'NOx'],
         **bi('name', *name), **bi('type', 'Obszar kontroli emisji: SOx i PM, NOx', 'Emission control area: SOx and PM, NOx'),
         **bi('legal_basis', *basis), **bi('boundary', *boundary), **bi('requirements', *req), **bi('warn', *warn),
         **bi('effective', *eff), 'sources': src, **GEOM_NOTE, **(extra or {})}
    if frm:
        p['from'] = frm
    return feat(geom, calc, p)

# ---------------------------------------------------------------- North American ECA
pac_line = coast_cut(geodesic(P('na_pacific')), 'NA Pacific')
pac, pac_calc = sea((-160.0, 29.0, -114.0, 62.0), pac_line, [(-125.0, 40.0), (-135.0, 55.0), (-150.0, 59.5)], 'NA Pacific',
                    outside=[(-130.0, 40.0), (-118.0, 30.5)])
atl_line = coast_cut(geodesic(P('na_atlantic')), 'NA Atlantic')
atl, atl_calc = sea((-98.5, 17.0, -50.0, 61.5), atl_line, [(-74.0, 35.0), (-90.0, 27.0), (-60.0, 47.0)], 'NA Atlantic',
                    outside=[(-85.0, 59.0), (-62.0, 60.5), (-60.0, 30.0), (-88.0, 23.0)])
haw, haw_calc = polygon(P('na_hawaii'), 'Hawaii', inside=[(-157.0, 21.0)], outside=[(-160.0, 15.0)])
car, car_calc = polygon(P('us_caribbean'), 'US Caribbean', inside=[(-66.5, 18.0), (-64.8, 17.7)], outside=[(-68.5, 18.5)])
# ---------------------------------------------------------------- Canadian Arctic (segment .1 to Hans Island, across it, segment .2)
ca_line = coast_cut(geodesic(P('canadian_arctic')), 'Canadian Arctic')
arc, arc_calc = sea((-141.5, 50.0, -50.0, 87.5), ca_line, [(-85.0, 60.0), (-133.0, 70.5), (-85.0, 74.3)], 'Canadian Arctic',
                    outside=[(-60.0, 70.0), (-150.0, 75.0), (-60.0, 58.0)])
# ---------------------------------------------------------------- Norwegian Sea (Annex II reg. 13.9.4)
nor_line = coast_cut(geodesic(P('norwegian_sea')), 'Norwegian Sea')
# closed over land through Norway, Sweden and Finland (construction line, checked to be on land)
NOR_LAND = [nor_line[-1], (6.0, 62.02), (7.0, 62.0), (8.5, 62.0), (10.5, 62.3), (13.5, 63.5), (16.0, 65.0), (18.0, 66.0), (23.0, 68.0), (27.5, 69.0), (29.5, 69.4), (30.6, 69.7), nor_line[0]]
land_path(NOR_LAND[1:-1], 'Norwegian Sea: Scandinavia')  # the short end legs may cross fjords
nor, nor_calc = polygon(nor_line + NOR_LAND[1:-1], 'Norwegian Sea', inside=[(10.0, 67.0), (14.5, 68.0), (20.0, 71.0), (2.0, 63.5)],
                        outside=[(10.0, 75.0), (0.5, 62.2), (35.0, 75.0), (5.0, 61.95), (33.0, 70.0)])
nor_calc = nor_calc.intersection(nor.buffer(0.05, 8))
# ---------------------------------------------------------------- North-East Atlantic
ne = P('ne_atlantic')                                   # points 1..157
TRAFALGAR, SPARTEL = (-(6 + 2 / 60), 36 + 11 / 60), (-(5 + 55 / 60), 35 + 48 / 60)
GB = [(-4.3, 58.0), (-4.8, 57.6), (-4.5, 57.0), (-4.0, 56.0), (-3.0, 55.2), (-2.5, 54.0), (-2.3, 53.0), (-2.0, 52.0), (-2.0, 51.2), (-3.0, 50.8), (-4.0, 50.6), (-4.5, 50.45), (-5.0, 50.3)]
land_path(GB, 'NE Atlantic: Great Britain')
FR_ES = [(-4.2, 48.5), (-3.0, 48.0), (-1.5, 47.6), (-0.5, 46.5), (-0.3, 46.0), (0.0, 45.0), (-0.8, 44.0), (-1.8, 43.0), (-4.0, 41.0), (-5.5, 37.5), (-5.95, 36.5)]
land_path(FR_ES, 'NE Atlantic: France–Spain')
traf_land = to_land(TRAFALGAR, SPARTEL, 'Trafalgar')
land_path([FR_ES[-1], traf_land], 'NE Atlantic: Cádiz')
ring = [*ne[:29],                                       # 1..29: north, east of Iceland/Faroes, 62°N 4°W, 58°33.94'N 4°W (Scottish coast)
        *GB,                                            # over Great Britain to Cornwall at 5°W
        (-5.0, 48.5),                                   # 5°W south to 48°30'N (south-western limit of the North Sea area)
        *FR_ES,                                         # 48°30'N east to the French coast, over France and Spain
        traf_land, TRAFALGAR,                           # Cape Trafalgar, then the Trafalgar–Spartel line to point 31
        *ne[30:],                                       # 31..157 outer limits: Spain/Portugal/France, UK, Ireland, Iceland, Greenland
        *P('canadian_arctic', range(174, 50, -1)),      # para 7.6: Canadian Arctic points 174 → 51 (south coast of Hans Island)
        *P('canadian_arctic', range(50, 22, -1))]       # para 7.7: points 50 → 23 (= point 1)
ring = geodesic(ring)
nea_poly = Polygon(ring).buffer(0)
assert nea_poly.is_valid
nea = nea_poly.difference(LAND)
bad = [s for s in [(-10.0, 53.0), (-5.0, 54.0), (-9.5, 40.0), (-20.0, 63.0), (-20.0, 70.0), (-60.0, 70.0), (-6.5, 46.0), (-5.0, 59.5)] if not nea.contains(Point(s))]
bad += [o for o in [(3.0, 56.0), (0.0, 50.2), (-5.5, 36.0), (15.0, 72.0), (-25.0, 45.0), (18.0, 56.0), (-4.0, 49.5)] if nea.contains(Point(o))]
assert not bad, f'NE Atlantic: wrong side {bad}'
nea_calc = nea_poly.intersection(nea.buffer(0.05, 8))

# ---------------------------------------------------------------- write
NA_NOX = ('NOx: silniki statków zbudowanych od 1.01.2016 muszą spełniać Tier III (prawidło 13.5).',
          'NOx: engines of ships constructed on or after 1 Jan 2016 must meet Tier III (regulation 13.5).',
          'NOx Tier III dla statków zbudowanych od 1.01.2016', 'NOx Tier III for ships constructed on or after 1 Jan 2016')
na_props = dict(basis=('MARPOL zał. VI, prawidła 13.6 i 14.3, dodatek VII; MEPC.190(60).', 'MARPOL Annex VI, regulations 13.6 and 14.3, Appendix VII; MEPC.190(60).'),
                nox=NA_NOX, eff=('SOx: od 1.08.2012 (0,10% S od 1.01.2015); NOx Tier III: statki zbudowane od 1.01.2016.',
                                 'SOx: since 1 Aug 2012 (0.10% S since 1 Jan 2015); NOx Tier III: ships constructed on or after 1 Jan 2016.'),
                src=[SRC_190, SRC_IE1, SRC_CIRC778, SRC_SOX])
write('stage3/eca.geojson', [
    eca('eca-na-pacific', pac, pac_calc, ('ECA Ameryki Północnej – Pacyfik', 'North American ECA – Pacific'), na_props['basis'],
        ('Wody u wybrzeży Pacyfiku USA i Kanady, ograniczone liniami geodezyjnymi przez 47 punktów (dodatek VII, ust. .1), ok. 200 Mm od brzegu.',
         'Sea area off the Pacific coasts of the United States and Canada, bounded by geodesic lines through 47 points (Appendix VII para .1), about 200 NM offshore.'),
        na_props['nox'], na_props['eff'], na_props['src']),
    eca('eca-na-atlantic', atl, atl_calc, ('ECA Ameryki Północnej – Atlantyk i Zatoka Meksykańska', 'North American ECA – Atlantic and Gulf of Mexico'), na_props['basis'],
        ('Wody u wybrzeży Atlantyku USA, Kanady i Francji (Saint-Pierre i Miquelon) oraz wybrzeża Zatoki Meksykańskiej USA, ograniczone liniami geodezyjnymi przez 206 punktów (ust. .2).',
         'Sea areas off the Atlantic coasts of the United States, Canada and France (Saint-Pierre-et-Miquelon) and the US Gulf of Mexico coast, bounded by geodesic lines through 206 points (para .2).'),
        na_props['nox'], na_props['eff'], na_props['src']),
    eca('eca-na-hawaii', haw, haw_calc, ('ECA Ameryki Północnej – Hawaje', 'North American ECA – Hawaii'), na_props['basis'],
        ('Wody wokół wysp Hawai‘i, Maui, Oahu, Moloka‘i, Ni‘ihau, Kaua‘i, Lāna‘i i Kaho‘olawe w obrębie 45 punktów (ust. .3).',
         'Sea area around the islands of Hawai‘i, Maui, Oahu, Moloka‘i, Ni‘ihau, Kaua‘i, Lāna‘i and Kaho‘olawe enclosed by 45 points (para .3).'),
        na_props['nox'], na_props['eff'], na_props['src']),
    eca('eca-us-caribbean', car, car_calc, ('ECA Morza Karaibskiego USA (Portoryko, Wyspy Dziewicze USA)', 'United States Caribbean Sea ECA (Puerto Rico, US Virgin Islands)'),
        ('MARPOL zał. VI, prawidła 13.6 i 14.3, dodatek VII; MEPC.202(62).', 'MARPOL Annex VI, regulations 13.6 and 14.3, Appendix VII; MEPC.202(62).'),
        ('Wody u wybrzeży Portoryko i Wysp Dziewiczych USA w obrębie 55 punktów (dodatek VII).', 'Sea area off Puerto Rico and the US Virgin Islands enclosed by 55 points (Appendix VII).'),
        NA_NOX, ('SOx: od 1.01.2014 (0,10% S od 1.01.2015); NOx Tier III: statki zbudowane od 1.01.2016.', 'SOx: since 1 Jan 2014 (0.10% S since 1 Jan 2015); NOx Tier III: ships constructed on or after 1 Jan 2016.'),
        [SRC_202, SRC_IE2, SRC_CIRC778, SRC_SOX]),
    eca('eca-canadian-arctic', arc, arc_calc, ('ECA Arktyki Kanadyjskiej', 'Canadian Arctic ECA'),
        ('MARPOL zał. VI, prawidła 13.6.5 i 14.3.6, dodatek VII ust. 5; MEPC.392(82).', 'MARPOL Annex VI, regulations 13.6.5 and 14.3.6, Appendix VII paragraph 5; MEPC.392(82).'),
        ('Wody między wybrzeżem Kanady a linią 179 punktów: od lądu Jukonu (68°54′N 137°W) do wyspy Hansa i dalej do wybrzeża Nowej Fundlandii i Labradoru (60°N 64°09,6′W).',
         'Waters between the Canadian coast and a line of 179 points: from the Yukon mainland (68°54′N 137°W) to Hans Island and on to the coast of Newfoundland and Labrador (60°N 64°09.6′W).'),
        ('NOx: Tier III dla statków zbudowanych od 1.01.2025 (prawidło 13.5.1.3.1).', 'NOx: Tier III for ships constructed on or after 1 Jan 2025 (regulation 13.5.1.3.1).',
         'NOx Tier III dla statków zbudowanych od 1.01.2025', 'NOx Tier III for ships constructed on or after 1 Jan 2025'),
        ('Weszło w życie 1.03.2026 (MEPC.392(82)); wymogi SOx od 1.03.2027 (MEPC.1/Circ.778/Rev.5).', 'Entered into force 1 Mar 2026 (MEPC.392(82)); SOx requirements from 1 Mar 2027 (MEPC.1/Circ.778/Rev.5).'), [SRC_392, SRC_CIRC778], frm='2027-03-01'),
], {'generator': 'tools/build_regzones_eca.py', 'stage': 3, 'region': 'world', 'extent': [-180, -90, 180, 90], **DISC,
    'license': 'Natural Earth (public domain) + coordinates from MARPOL Annex VI Appendix VII.',
    **bi('title', 'MARPOL zał. VI: obszary kontroli emisji – świat', 'MARPOL Annex VI: emission control areas – world')})

write('stage2/eca_atlantic.geojson', [
    eca('eca-norwegian-sea', nor, nor_calc, ('ECA Morza Norweskiego', 'Norwegian Sea ECA'),
        ('MARPOL zał. VI, prawidła 13.6.6 i 14.3.7 (MEPC.392(82)); obszar jak w zał. II, prawidło 13.9.4 (MEPC.315(74)).',
         'MARPOL Annex VI, regulations 13.6.6 and 14.3.7 (MEPC.392(82)); area as defined in Annex II, regulation 13.9.4 (MEPC.315(74)).'),
        ('Wody między wybrzeżem Norwegii a linią 29 punktów od 69°47,69′N 30°49,06′E do 62°N 4°52,35′E (zał. II, prawidło 13.9.4).',
         'Waters between the Norwegian coast and a line of 29 points from 69°47.69′N 30°49.06′E to 62°N 4°52.35′E (Annex II, regulation 13.9.4).'),
        ('NOx: Tier III dla statków zbudowanych od 1.03.2026 (prawidło 13.5.1.2.3: umowa budowy od 1.03.2026, stępka od 1.09.2026 albo dostawa od 1.03.2030).',
         'NOx: Tier III for ships constructed on or after 1 Mar 2026 (regulation 13.5.1.2.3: building contract from 1 Mar 2026, keel from 1 Sep 2026 or delivery from 1 Mar 2030).',
         'NOx Tier III dla statków zbudowanych od 1.03.2026', 'NOx Tier III for ships constructed on or after 1 Mar 2026'),
        ('Weszło w życie 1.03.2026 (MEPC.392(82)); wymogi SOx od 1.03.2027 (MEPC.1/Circ.778/Rev.5).', 'Entered into force 1 Mar 2026 (MEPC.392(82)); SOx requirements from 1 Mar 2027 (MEPC.1/Circ.778/Rev.5).'), [SRC_392, SRC_315, SRC_CIRC778], frm='2027-03-01'),
    eca('eca-ne-atlantic', nea, nea_calc, ('ECA Północno-Wschodniego Atlantyku', 'North-East Atlantic ECA'),
        ('MARPOL zał. VI, prawidła 13.6.7 i 14.3.8, dodatek VII; MEPC.407(84).', 'MARPOL Annex VI, regulations 13.6.7 and 14.3.8, Appendix VII; MEPC.407(84).'),
        ('Wyłączne strefy ekonomiczne i morza terytorialne (do 200 Mm) Grenlandii, Islandii, Wysp Owczych, Irlandii oraz części kontynentalnych Wielkiej Brytanii, Francji, Hiszpanii i Portugalii, '
         'bez obszaru Morza Północnego; granica zewnętrzna – 157 punktów i odcinki granicy ECA Arktyki Kanadyjskiej.',
         'Exclusive economic zones and territorial seas (up to 200 NM) of Greenland, Iceland, the Faroes, Ireland and the mainlands of the UK, France, Spain and Portugal, '
         'excluding the North Sea area; outer limit – 157 points and parts of the Canadian Arctic ECA limit.'),
        ('NOx: Tier III dla statków zbudowanych od 1.01.2027 (prawidło 13.5.1.3.2: umowa budowy od 1.01.2027, stępka od 1.07.2027 albo dostawa od 1.01.2031).',
         'NOx: Tier III for ships constructed on or after 1 Jan 2027 (regulation 13.5.1.3.2: building contract from 1 Jan 2027, keel from 1 Jul 2027 or delivery from 1 Jan 2031).',
         'NOx Tier III dla statków zbudowanych od 1.01.2027', 'NOx Tier III for ships constructed on or after 1 Jan 2027'),
        ('Wejdzie w życie 1.09.2027 (MEPC.407(84), pkt 3), jeśli poprawki zostaną przyjęte 1.03.2027. Wymogi SOx od 1.09.2028 wg DNV (17.06.2026); tej daty nie ma w tekście uchwały – do weryfikacji w MEPC.1/Circ.778 po aktualizacji.',
         'Enters into force 1 Sep 2027 (MEPC.407(84), para 3) if the amendments are accepted on 1 Mar 2027. SOx requirements from 1 Sep 2028 per DNV (17 Jun 2026); the date is not in the resolution text – to be verified in an updated MEPC.1/Circ.778.'),
        [SRC_407, 'https://www.dnv.com/news/2026/north-east-atlantic-joins-the-expanding-network-of-ecas/'], frm='2028-09-01',
        extra=bi('uncertain', 'Granica od strony lądu przez Wielką Brytanię, Francję i Hiszpanię to linie pomocnicze na lądzie; w kanale La Manche granicą jest 5°W i 48°30′N (obszar Morza Północnego).',
                 'The landward closure through Great Britain, France and Spain uses construction lines on land; in the English Channel the limit is 5°W and 48°30′N (North Sea area).')),
], {'generator': 'tools/build_regzones_eca.py', 'stage': 2, 'region': 'europe', 'extent': [-75.0, 35.0, 40.0, 87.5], **DISC,
    'license': 'Natural Earth (public domain) + coordinates from MARPOL Annex VI Appendix VII and Annex II reg. 13.9.4.',
    **bi('title', 'MARPOL zał. VI: ECA Morza Norweskiego i Płn.-Wsch. Atlantyku', 'MARPOL Annex VI: Norwegian Sea and North-East Atlantic ECAs')})

# ---------------------------------------------------------------- manifest
idx = json.loads((OUT / 'index.json').read_text())
lst = idx['layers']['eca']
lst[:] = [e for e in lst if e['url'] not in ('data/regzones/stage3/eca.geojson', 'data/regzones/stage2/eca_atlantic.geojson')]
lst += [{'url': 'data/regzones/stage2/eca_atlantic.geojson', 'stage': 2, 'region': 'europe', 'extent': [-75.0, 35.0, 40.0, 87.5], 'status': 'ok'},
        {'url': 'data/regzones/stage3/eca.geojson', 'stage': 3, 'region': 'world', 'extent': [-180, -90, 180, 90], 'status': 'ok'}]
lst.sort(key=lambda e: (e['stage'], e['url']))
(OUT / 'index.json').write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
