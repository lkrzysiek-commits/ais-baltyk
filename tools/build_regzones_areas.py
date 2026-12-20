#!/usr/bin/env python3
"""Builds Stage 2 (Europe) and Stage 3 (world) areas whose limits are written in the regulations:

  stage2/eca.geojson            Mediterranean Sea ECA (SOx, PM)               MARPOL Annex VI App. VII, MEPC.361(79)
  stage2/special_areas.geojson  Mediterranean and Black Sea (Annexes I, V)    MARPOL Annexes I, V (text: 33 CFR 151.06)
  stage2/loadlines.geojson      Zones I/II, Summer, Tropical, Med, Black Sea  ICLL 1966 Annex II (text: 46 CFR 42.30)
  stage3/special_areas.geojson  Red Sea, Gulfs, Gulf of Aden, Antarctic, Oman area, Southern South African
                                waters, Wider Caribbean                       MARPOL Annexes I, II, V (33 CFR 151.06)
  stage3/eca.geojson, stage3/loadlines.geojson  empty, with a to-do (see README)

Method. Where a regulation bounds an area by a line between two points or by a parallel/meridian
from coast to coast, the line is drawn as a cut through Natural Earth 1:10m water, extended a
little into land at both ends (checked: both ends must be on land), and the area is the water
component that contains a seed point inside it. Rhumb lines are drawn straight in Mercator.
Areas given as a list of coordinates (Oman area, Southern South African waters) are that
polygon minus land. Construction points over land have no legal meaning; they are checked to
lie on land.

Each feature has properties.calc: the area grown by ~5 km and cut back at the legal lines, so the
route planner does not lose ports and coastal legs to the generalised coastline.

Run: python3 tools/build_regzones_areas.py /path/to/natural-earth-vector
"""
import json, sys, pathlib, math
from shapely.geometry import shape, mapping, Polygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import prepared

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'regzones'
NE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'natural-earth-vector') / 'geojson'
STAGE1 = (-20.0, 46.0, 31.0, 68.0)
STAGE2 = (-35.0, 25.0, 45.0, 82.0)
SIMPLIFY = 0.01

def dm(d, m=0, s=0):
    return d + m / 60 + s / 3600

def load(name):
    g = json.loads((NE / name).read_text())
    return unary_union([shape(f['geometry']) for f in g['features']])

LAND = unary_union([load('ne_10m_land.geojson'), load('ne_10m_minor_islands.geojson')])
LANDP = prepared.prep(LAND)

def must_be_land(pts, label):
    for x, y in pts:
        if not LANDP.contains(Point(x, y)):
            raise SystemExit(f'{label}: point {x},{y} is not on land')

def land_path(pts, label, step=0.05):
    """Construction line over land: every sample along it must be on land."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        must_be_land([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)], label)

def merc(y):
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(y) / 2)))

def imerc(m):
    return math.degrees(2 * math.atan(math.exp(math.radians(m))) - math.pi / 2)

def rhumb(a, b, n=64):
    """Rhumb line a→b (lon, lat): straight in Mercator."""
    ma, mb = merc(a[1]), merc(b[1])
    return [(a[0] + (b[0] - a[0]) * i / n, imerc(ma + (mb - ma) * i / n)) for i in range(n + 1)]

def extend(pts, d, label, start=True):
    """Extends a cut line beyond both ends (by the smallest of 0.01°, 0.02° … d that reaches land),
    so the cut closes against the Natural Earth coast. Fails if an end cannot reach land."""
    def ext(p, q):     # from q through p, outwards
        l = math.hypot(p[0] - q[0], p[1] - q[1])
        for k in range(1, int(round(d / 0.01)) + 1):
            c = (p[0] + (p[0] - q[0]) / l * k * 0.01, p[1] + (p[1] - q[1]) / l * k * 0.01)
            if LANDP.contains(Point(c)):
                return c
        # The point lies off the generalised coast: join it to the nearest Natural Earth coast point.
        from shapely.ops import nearest_points
        c = nearest_points(LAND.boundary, Point(p))[0]
        l = math.hypot(c.x - p[0], c.y - p[1])
        if l > 0.1:
            raise SystemExit(f'{label}: end {p} is {l:.2f}° from land')
        q2 = (c.x + (c.x - p[0]) / l * 0.01, c.y + (c.y - p[1]) / l * 0.01)
        print(f'  {label}: end {p} joined to the coast {l * 111:.1f} km away')
        return q2
    return ([ext(pts[0], pts[1])] if start else []) + [*pts, ext(pts[-1], pts[-2])]

def sea(bbox, cuts, seed, label, exclude=None):
    """Water component of bbox containing seed, after cutting along the lines.
    Returns (display, calc)."""
    bb = box(*bbox)
    water = bb.difference(LAND)
    cutg = unary_union([LineString(c).buffer(2e-5) for c in cuts]) if cuts else None
    if cutg is not None:
        water = water.difference(cutg)
    parts = list(getattr(water, 'geoms', [water]))
    main = [p for p in parts if p.contains(Point(seed))]
    if len(main) != 1:
        raise SystemExit(f'{label}: seed not in exactly one water part')
    main = main[0]
    others = unary_union([p for p in parts if p is not main])
    if exclude is not None:
        main = main.difference(exclude)
    calc = main.buffer(0.05, 8).intersection(bb).difference(others)
    if exclude is not None:
        calc = calc.difference(exclude)
    if cutg is not None:   # put the legal line itself back into calc
        calc = calc.union(cutg.intersection(main.buffer(1e-4)))
    return main, calc

def clean(g, region=None):
    if region is not None:
        g = g.intersection(region)
    g = g.difference(LAND).simplify(SIMPLIFY, preserve_topology=True).buffer(0)
    polys = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.001]
    return unary_union(polys)

def rnd(c, k=4):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(c[0], k), round(c[1], k)]
    return [rnd(x, k) for x in c]

def feat(geom, props, calc=None):
    g = mapping(geom)
    if calc is not None:
        calc = calc.simplify(0.003, preserve_topology=True).buffer(0)
        props = {**props, 'calc': rnd(mapping(calc)['coordinates'])}
    return {'type': 'Feature', 'properties': props, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}}

def bi(key, pl, en):
    return {key + '_pl': pl, key + '_en': en}

def write(path, features, meta):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': meta, 'features': features}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(path, round(p.stat().st_size / 1024), 'KB')

def template(path, meta, todo_pl, todo_en, src):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'metadata': {**meta, **bi('todo', todo_pl, todo_en), 'source': src, 'status': 'EMPTY'},
                             'features': []}, ensure_ascii=False, indent=1) + '\n')
    print(path, 'EMPTY')

GEOM_NOTE = bi('geometry_note',
    'Granice morskie według tekstu przepisu (linie loksodromiczne rysowane w odwzorowaniu Merkatora); linia brzegowa: Natural Earth 1:10m (domena publiczna), '
    'uproszczona o ok. 1 km. Geometria przybliżona (tools/build_regzones_areas.py).',
    'Sea limits as written in the regulation (rhumb lines drawn in Mercator); coastline: Natural Earth 1:10m (public domain), '
    'simplified by about 1 km. Approximate geometry (tools/build_regzones_areas.py).')
DISC = bi('disclaimer', 'Mapa ma charakter informacyjny i nie zastępuje oficjalnych map, publikacji nautycznych ani przepisów.',
          'The map is for information only and does not replace official charts, nautical publications or regulations.')
LIC = 'Natural Earth (public domain) + limits from IMO convention texts (via 33 CFR 151.06, 46 CFR 42.30, MEPC.361(79)); texts: own summary with sources per feature.'
def meta(stage, region, extent, title_pl, title_en, **extra):
    return {'generator': 'tools/build_regzones_areas.py', 'stage': stage, 'region': region, 'extent': extent, **DISC, 'license': LIC,
            **bi('title', title_pl, title_en), **extra}

SRC_CIRC778 = 'https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf'
SRC_151 = 'https://www.law.cornell.edu/cfr/text/33/151.06'
SRC_SA = [SRC_151, SRC_CIRC778]
SRC_MED_ECA = ['https://wwwcdn.imo.org/localresources/en/OurWork/Environment/Documents/annex/resolution%20MEPC%20361(79).pdf',
               'https://www.bundeskanzleramt.gv.at/dam/jcr:0b836a09-0902-4a15-b6e4-c9d2d3126a15/61_10_beilage_en_3_6.pdf', SRC_CIRC778]
SRC_GARB = ['https://wwwcdn.imo.org/localresources/en/OurWork/Environment/Documents/Simplified%20overview%20of%20the%20discharge%20provisions%20of%20the%20revised%20MARPOL%20Annex%20V.pdf']
LL_SRC = ['https://www.law.cornell.edu/cfr/text/46/42.30-5', 'https://www.law.cornell.edu/cfr/text/46/42.30-15', 'https://www.law.cornell.edu/cfr/text/46/42.30-20',
          'https://www.law.cornell.edu/cfr/text/46/42.30-25', 'https://www.law.cornell.edu/cfr/text/46/42.30-30', 'https://www.law.cornell.edu/cfr/text/46/42.30-35']

# ============================================================== shared lines
# 33 CFR 151.06(a)(1): Mediterranean "bounded to the west by the Straits of Gibraltar at the meridian of 5°36'W";
# (a)(1),(3): boundary between the Mediterranean and the Black Sea "constituted by the 41°N parallel".
GIB_SA = [(-dm(5, 36), 35.3), (-dm(5, 36), 36.4)]
land_path([GIB_SA[0], (-dm(5, 36), 35.75)], 'Gibraltar S'); land_path([(-dm(5, 36), 36.1), GIB_SA[1]], 'Gibraltar N')
BOSPH = [(28.9, 41.0), (29.06, 41.0)]          # the 41°N parallel crosses water only at the Bosphorus mouth (28.93–29.02°E)
must_be_land(BOSPH, 'Bosphorus')
MED_SEED, BLACK_SEED = (18.0, 35.0), (34.0, 43.0)

# MARPOL Annex VI App. VII para 4 (MEPC.361(79)): Mediterranean ECA.
TRAFALGAR, SPARTEL = (-dm(6, 2), dm(36, 11)), (-dm(5, 55), dm(35, 48))
MEHMETCIK, KUMKALE = (dm(26, 11), dm(40, 3)), (dm(26, 12), dm(40, 1))
# Suez Canal area excluded (MEPC.361(79)); the source prints the third point as 32°32'62"E (sic) – taken as 32°33'02"E.
SUEZ_EXCL = Polygon([(32 + 16 / 60, dm(31, 29)), (dm(32, 28, 48), dm(31, 29)), (dm(32, 33, 2), dm(31, 14)), (32 + 16 / 60, dm(31, 14))])

# 33 CFR 151.06(a)(4),(6): Ras si Ane – Husn Murad. Paragraph (4) gives Ras si Ane 12°8.5'N, paragraph (6) 12°28.5'N;
# 12°28.5'N lies on the Natural Earth coast (12°8.5'N is inland, ~37 km away), so 12°28.5'N is used.
RAS_SI_ANE, HUSN_MURAD = (dm(43, 19.6), dm(12, 28.5)), (dm(43, 30.2), dm(12, 40.4))
RAS_ASIR, RAS_FARTAK = (dm(51, 16.9), dm(11, 50)), (dm(52, 13.8), dm(15, 35))
RAS_AL_HADD, RAS_AL_FASTEH = (dm(59, 48), dm(22, 30)), (dm(61, 25), dm(25, 4))

# ============================================================== Stage 2: ECA
med_eca, med_eca_calc = sea((-7.5, 30.0, 37.0, 47.5), [extend(rhumb(TRAFALGAR, SPARTEL, 8), 0.1, 'Trafalgar–Spartel'),
                                                       extend(rhumb(MEHMETCIK, KUMKALE, 4), 0.05, 'Çanakkale')],
                            MED_SEED, 'Med ECA', exclude=SUEZ_EXCL)
S2X = list(STAGE2)
write('stage2/eca.geojson', [
    feat(clean(med_eca), {'id': 'eca-mediterranean', 'layer': 'eca', 'style': 'fill', 'rule': 'eca', 'pollutants': ['SOx', 'PM'],
        'in_effect': {'SOx': '2025-05-01'},
        **bi('name', 'ECA Morza Śródziemnego (SOx, PM)', 'Mediterranean Sea ECA (SOx, PM)'),
        **bi('type', 'Obszar kontroli emisji: SOx i PM (bez NOx)', 'Emission control area: SOx and PM (no NOx)'),
        **bi('legal_basis', 'MARPOL zał. VI, prawidło 14.3 i dodatek VII ust. 4; MEPC.361(79).', 'MARPOL Annex VI, regulation 14.3 and Appendix VII paragraph 4; MEPC.361(79).'),
        **bi('boundary', 'Wody Morza Śródziemnego ograniczone wybrzeżami Europy, Afryki i Azji: na zachodzie linia przylądek Trafalgar (36°11′N 6°02′W) – przylądek Spartel (35°48′N 5°55′W); '
             'w Cieśninie Dardanelskiej linia Mehmetçik Burnu (40°03′N 26°11′E) – Kumkale Burnu (40°01′N 26°12′E); bez obszaru Kanału Sueskiego na południe od 31°29′N.',
             'Waters of the Mediterranean bounded by the coasts of Europe, Africa and Asia: to the west the line Cape Trafalgar (36°11′N 6°02′W) – Cape Spartel (35°48′N 5°55′W); '
             'in the Dardanelles the line Mehmetcik Burnu (40°03′N 26°11′E) – Kumkale Burnu (40°01′N 26°12′E); excluding the Suez Canal area south of 31°29′N.'),
        **bi('requirements', ['SOx i PM: paliwo o zawartości siarki ≤0,10% m/m (prawidło 14.4) albo metoda równoważna (prawidło 4). Wymogów NOx Tier III ten obszar nie obejmuje.'],
             ['SOx and PM: fuel oil sulphur content ≤0.10% m/m (regulation 14.4) or an equivalent method (regulation 4). No NOx Tier III requirement in this area.']),
        **bi('warn', ['Wymagane paliwo ≤0,10% S (lub metoda równoważna)'], ['Fuel ≤0.10% S required (or equivalent method)']),
        **bi('effective', 'Od 1.05.2025 (weszło w życie 1.05.2024).', 'From 1 May 2025 (entered into force 1 May 2024).'),
        **bi('uncertain', 'Trzeci punkt obszaru Kanału Sueskiego w źródle zapisano jako 32°32′62″E (błąd w tekście) – przyjęto 32°33′02″E.',
             'The third point of the Suez Canal area is printed as 32°32′62″E in the source (typo) – 32°33′02″E is used.'),
        'sources': SRC_MED_ECA, **GEOM_NOTE}, med_eca_calc),
], meta(2, 'europe', S2X, 'MARPOL zał. VI: obszary kontroli emisji – Europa', 'MARPOL Annex VI: emission control areas – Europe',
        **bi('missing', 'Brak geometrii: ECA Morza Norweskiego (wymogi SOx od 1.03.2027) i ECA Północno-Wschodniego Atlantyku (SOx od 1.09.2028) – współrzędne są w dodatku VII zał. VI '
             '(rezolucje MEPC.392(82) i MEPC.407(84)), do których nie było dostępu. Uzupełnij tylko z tekstu rezolucji.',
             'No geometry: Norwegian Sea ECA (SOx requirements from 1 Mar 2027) and North-East Atlantic ECA (SOx from 1 Sep 2028) – the coordinates are in Annex VI Appendix VII '
             '(resolutions MEPC.392(82) and MEPC.407(84)), which could not be accessed. Fill only from the resolution text.')))

# ============================================================== Stage 2: special areas
med, med_calc = sea((-7.5, 30.0, 37.0, 47.5), [GIB_SA, BOSPH], MED_SEED, 'Med SA')
black, black_calc = sea((26.0, 40.5, 42.0, 47.5), [BOSPH], BLACK_SEED, 'Black Sea')
MED_DEF = bi('boundary', 'Morze Śródziemne właściwe z zatokami i morzami (w tym Morze Marmara); granica z Morzem Czarnym: równoleżnik 41°N; na zachodzie Cieśnina Gibraltarska na południku 5°36′W.',
             'The Mediterranean Sea proper including the gulfs and seas therein (incl. the Sea of Marmara); boundary with the Black Sea: the 41°N parallel; to the west the Straits of Gibraltar at the meridian of 5°36′W.')
BLACK_DEF = bi('boundary', 'Morze Czarne właściwe; granica z Morzem Śródziemnym: równoleżnik 41°N.', 'The Black Sea proper; boundary with the Mediterranean: the 41°N parallel.')
AZOV = bi('uncertain', 'Tekst mówi „Morze Czarne właściwe”; Morze Azowskie włączono, bo łączy się z nim bez wyznaczonej granicy – do weryfikacji.',
          'The text says "the Black Sea proper"; the Sea of Azov is included as no boundary is given – to be verified.')
A1_REQ = bi('requirements', ['Zakaz zrzutu ładunku olejowego z rejonu ładunkowego zbiornikowców; wody zęzowe z maszynowni tylko ≤15 ppm przez urządzenie filtrujące z alarmem i automatycznym zatrzymaniem.'],
            ['No discharge of oil from the cargo area of oil tankers; machinery space bilge water only at ≤15 ppm through filtering equipment with alarm and automatic stopping device.'])
A1_UNC = 'Numery prawideł zał. I (15 i 34) podano według najlepszej wiedzy – do weryfikacji w tekście konwencji.'
A1_UNC_EN = 'Annex I regulation numbers (15 and 34) given to the best of knowledge – verify against the convention text.'
A5_REQ = bi('requirements', ['Zrzut odpadków zakazany z wyjątkiem rozdrobnionych odpadów żywnościowych (>12 Mm od lądu, statek w drodze) oraz – na warunkach prawidła 6.1.2 – niektórych wód z mycia ładowni. Szczegóły w warstwie E.'],
            ['Garbage discharge prohibited except comminuted food waste (>12 NM from land, ship en route) and, under regulation 6.1.2 conditions, some hold wash water. Details in layer E.'])
A2_REQ = bi('requirements', ['Zakaz zrzutu substancji ciekłych szkodliwych (NLS) i mieszanin je zawierających w Antarktyce (zał. II, prawidło 13.8).'],
            ['Discharge of noxious liquid substances or mixtures containing them is prohibited in the Antarctic area (Annex II, regulation 13.8).'])
NIE = bi('not_in_effect_note', 'Obszar ustanowiony, ale wymogi jeszcze nie obowiązują: nie wszystkie państwa nadbrzeżne zgłosiły odpowiednie urządzenia odbiorcze (MEPC.1/Circ.778/Rev.5).',
         'Area designated but requirements not yet in effect: not all coastal Parties have notified adequate reception facilities (MEPC.1/Circ.778/Rev.5).')

def sa(id_, annex, geom, calc, name, basis, eff, req, defn, src, extra=None, not_in_effect=False):
    warn = [f'Obszar specjalny MARPOL zał. {annex}' + (' (wymogi jeszcze nie obowiązują)' if not_in_effect else '')], \
           [f'MARPOL Annex {annex} special area' + (' (requirements not yet in effect)' if not_in_effect else '')]
    p = {'id': id_, 'layer': 'special', 'annex': annex, 'style': 'fill', 'rule': 'sa' + annex,
         **bi('name', *name), **bi('type', f'Obszar specjalny MARPOL, zał. {annex}', f'MARPOL special area, Annex {annex}'),
         **bi('legal_basis', *basis), **defn, **req, **bi('effective', *eff), **bi('warn', *warn), 'sources': src, **GEOM_NOTE, **(extra or {})}
    if not_in_effect:
        p.update({'not_in_effect': True, **NIE})
    return feat(clean(geom), p, calc)

write('stage2/special_areas.geojson', [
    sa('sa-med-1', 'I', med, med_calc, ('Morze Śródziemne – obszar specjalny zał. I (olej)', 'Mediterranean Sea – Annex I special area (oil)'),
       ('MARPOL zał. I, prawidło 1.11.1.', 'MARPOL Annex I, regulation 1.11.1.'), ('Od 2.10.1983.', 'Since 2 Oct 1983.'), A1_REQ, MED_DEF, SRC_SA,
       bi('uncertain', A1_UNC, A1_UNC_EN)),
    sa('sa-med-5', 'V', med, med_calc, ('Morze Śródziemne – obszar specjalny zał. V (odpady)', 'Mediterranean Sea – Annex V special area (garbage)'),
       ('MARPOL zał. V, prawidła 1 i 6; MEPC.172(57).', 'MARPOL Annex V, regulations 1 and 6; MEPC.172(57).'), ('Od 1.05.2009.', 'Since 1 May 2009.'), A5_REQ, MED_DEF, [*SRC_SA, *SRC_GARB]),
    sa('sa-black-1', 'I', black, black_calc, ('Morze Czarne – obszar specjalny zał. I (olej)', 'Black Sea – Annex I special area (oil)'),
       ('MARPOL zał. I, prawidło 1.11.3.', 'MARPOL Annex I, regulation 1.11.3.'), ('Wymogi jeszcze nie obowiązują.', 'Requirements not yet in effect.'), A1_REQ, BLACK_DEF, SRC_SA,
       bi('uncertain', AZOV['uncertain_pl'] + ' ' + A1_UNC, AZOV['uncertain_en'] + ' ' + A1_UNC_EN), not_in_effect=True),
    sa('sa-black-5', 'V', black, black_calc, ('Morze Czarne – obszar specjalny zał. V (odpady)', 'Black Sea – Annex V special area (garbage)'),
       ('MARPOL zał. V, prawidło 1.', 'MARPOL Annex V, regulation 1.'), ('Wymogi jeszcze nie obowiązują.', 'Requirements not yet in effect.'), A5_REQ, BLACK_DEF, [*SRC_SA, *SRC_GARB],
       AZOV, not_in_effect=True),
], meta(2, 'europe', S2X, 'MARPOL: obszary specjalne – Europa', 'MARPOL: special areas – Europe'))

# ============================================================== Stage 2: load lines
# Cape Toriñana (Cabo Touriñán) and Cap Sicié are named in the convention without coordinates.
# Positions: Cabo Touriñán 43°02'N 9°18'W (Wikipedia "List of extreme points of Spain", CC BY-SA);
# Cap Sicié 43.0461N 5.8589E (aroundus.com / sea-seek.com). Both to be verified against a chart.
TORINANA = (-9.30, dm(43, 2))
SICIE = (5.85889, 43.04611)
NAMED_UNC = bi('uncertain', 'Przylądki Toriñana i Sicié są w konwencji podane z nazwy; ich współrzędne (43°02′N 9°18′W; 43,046°N 5,859°E) pochodzą z otwartych źródeł (Wikipedia, sea-seek.com) – do weryfikacji na mapie.',
               'Capes Toriñana and Sicié are named in the convention without coordinates; their positions (43°02′N 9°18′W; 43.046°N 5.859°E) come from open sources (Wikipedia, sea-seek.com) – to be verified on a chart.')
LL_NOTE = bi('ll_note', 'Tekst Międzynarodowej konwencji o liniach ładunkowych, 1966, zał. II cytowany za 46 CFR 42.30 (tekst publiczny USA odpowiadający konwencji).',
             'Text of the International Convention on Load Lines, 1966, Annex II quoted from 46 CFR 42.30 (US public text mirroring the convention).')
ext2 = box(*STAGE2).difference(box(*STAGE1))
# Zone II southern limit inside the Stage 2 extent: 36°N from 35°W to 25°W, rhumb line to Cape Toriñana.
# Closed over land: Galicia, the Pyrenees, the Alps, the Carpathians and Russia (north of the Sea of Azov) to 45°E.
INLAND = [(-8.6, 43.0), (-4.0, 42.8), (0.5, 42.7), (4.5, 45.5), (8.0, 46.3), (14.0, 47.0), (20.0, 48.5), (26.0, 48.5), (33.0, 49.5), (40.0, 49.0), (45.0, 49.0)]
Z2_LINE = extend(rhumb((-25.0, 36.0), TORINANA, 32), 0.15, 'Toriñana', start=False)
land_path([Z2_LINE[-1], *INLAND], 'Zone II inland')
Z2_SOUTH = [(-35.0, 36.0), *Z2_LINE, *INLAND, (45.0, 82.0), (-35.0, 82.0)]
north = Polygon(Z2_SOUTH)
assert north.is_valid
z1 = unary_union([box(-35.0, 60.0, 0.0, 82.0), box(-35.0, 45.0, -15.0, 60.0)])   # Zone I: west of 0° north of 60°N; west of 15°W north of 45°N
baltic_sea = box(9.0, 53.0, 31.0, 66.5).intersection(box(*STAGE1))                 # Baltic lies inside Stage 1, which is excluded anyway
z2 = north.difference(z1)
z2_wna = z2.intersection(box(-50.0, 0, -15.0, 90))       # WNA load line applies in Zone II between 15°W and 50°W (46 CFR 42.30-35)
z2_rest = z2.difference(box(-50.0, 0, -15.0, 90))
med_ll = med
black_n, black_s = black.intersection(box(26, 44.0, 42, 48)), black.difference(box(26, 44.0, 42, 48))
# Mediterranean winter seasonal area for ships ≤100 m (46 CFR 42.30-30(c)(1)).
SPAIN_3E = [(3.0, 40.0), (3.0, 42.05)]
must_be_land([SPAIN_3E[1]], 'Spain 3E')
SARD = [(3.0, 40.0), (8.75, 40.0)]
must_be_land([SARD[1]], 'Sardinia 40N')
BONIF = [(9.0, 40.95), (9.0, 41.65)]
must_be_land(BONIF, 'Bonifacio 9E')
CORSICA_N = (9.0, 42.62)
must_be_land([CORSICA_N], 'Corsica N 9E')
med_w, med_w_calc = sea((2.0, 39.0, 10.5, 44.5), [SPAIN_3E, SARD, BONIF, extend(rhumb(CORSICA_N, SICIE, 16), 0.05, 'Corsica–Sicié')], (5.0, 42.0), 'Med winter')
med_rest = med_ll.difference(med_w)
tropical = box(-20.0, 25.0, 0.0, 30.0)                                                     # tropical zone east of 20°W, south of 30°N (46 CFR 42.30-15(a))
red_sea, red_calc = sea((32.0, 11.5, 44.5, 30.5), [extend([RAS_SI_ANE, HUSN_MURAD], 0.08, 'Bab el-Mandeb')], (38.0, 20.0), 'Red Sea')
tropical_red = red_sea.intersection(box(*STAGE2))                                          # Red Sea included in the Tropical Zone (42.30-15(c)(1))
summer_atl = box(-35.0, 25.0, -dm(5, 36), 46.0).difference(north).difference(tropical)
def season(*rows):
    return [{'from': f, 'to': t, 'line': l} for f, t, l in rows]
def ll(id_, geom, calc, name, typ, basis, req, seasons, eff, extra=None, region=None):
    region = region or ext2
    return feat(clean(geom, region), {'id': id_, 'layer': 'loadline', 'style': 'fill', 'rule': 'll', **bi('name', *name), **bi('type', *typ),
        **bi('legal_basis', *basis), **bi('requirements', [req[0]], [req[1]]), 'seasons': seasons, **bi('effective', *eff),
        'sources': LL_SRC, **GEOM_NOTE, **(extra or {}),
        **bi('uncertain', ' '.join(x for x in ((extra or {}).get('uncertain_pl'), LL_NOTE['ll_note_pl']) if x),
             ' '.join(x for x in ((extra or {}).get('uncertain_en'), LL_NOTE['ll_note_en']) if x))}, calc.intersection(region) if calc is not None else None)
Z2_SEAS = {'all': season(('11-01', '03-31', 'W'), ('04-01', '10-31', 'S'))}
write('stage2/loadlines.geojson', [
    ll('ll-zone1', z1, z1, ('Północnoatlantycka zimowa strefa sezonowa I', 'North Atlantic Winter Seasonal Zone I'),
       ('Zimowa strefa sezonowa; statki ≤100 m – obszar linii WNA', 'Winter seasonal zone; ships ≤100 m – Winter North Atlantic area'),
       ('ICLL 1966, zał. II, strefa I (46 CFR 42.30-5(a)(1)); linia WNA: 46 CFR 42.30-35.', 'ICLL 1966, Annex II, Zone I (46 CFR 42.30-5(a)(1)); WNA load line: 46 CFR 42.30-35.'),
       ('Linia zimowa 16.10–15.04, letnia 16.04–15.10. Statki ≤100 m zimą: linia WNA.', 'Winter load line 16 Oct–15 Apr, summer 16 Apr–15 Oct. Ships ≤100 m in winter: WNA load line.'),
       {'gt100': season(('10-16', '04-15', 'W'), ('04-16', '10-15', 'S')), 'le100': season(('10-16', '04-15', 'WNA'), ('04-16', '10-15', 'S'))},
       ('Zima 16.10–15.04; lato 16.04–15.10.', 'Winter 16 Oct–15 Apr; summer 16 Apr–15 Oct.')),
    ll('ll-zone2-wna', z2_wna, z2_wna, ('Strefa II między 15°W a 50°W (linia WNA dla ≤100 m)', 'Zone II between 15°W and 50°W (WNA line for ≤100 m)'),
       ('Zimowa strefa sezonowa II', 'Winter seasonal zone II'),
       ('ICLL 1966, zał. II, strefa II (46 CFR 42.30-5(a)(2)); linia WNA: 46 CFR 42.30-35(a)(1).', 'ICLL 1966, Annex II, Zone II (46 CFR 42.30-5(a)(2)); WNA load line: 46 CFR 42.30-35(a)(1).'),
       ('Linia zimowa 1.11–31.03, letnia 1.04–31.10. Statki ≤100 m zimą: linia WNA.', 'Winter load line 1 Nov–31 Mar, summer 1 Apr–31 Oct. Ships ≤100 m in winter: WNA load line.'),
       {'gt100': season(('11-01', '03-31', 'W'), ('04-01', '10-31', 'S')), 'le100': season(('11-01', '03-31', 'WNA'), ('04-01', '10-31', 'S'))},
       ('Zima 1.11–31.03; lato 1.04–31.10.', 'Winter 1 Nov–31 Mar; summer 1 Apr–31 Oct.')),
    ll('ll-zone2', z2_rest, z2_rest, ('Północnoatlantycka zimowa strefa sezonowa II', 'North Atlantic Winter Seasonal Zone II'),
       ('Zimowa strefa sezonowa (m.in. Zatoka Biskajska, Morze Norweskie, Morze Barentsa)', 'Winter seasonal zone (incl. Bay of Biscay, Norwegian Sea, Barents Sea)'),
       ('ICLL 1966, zał. II, strefa II (46 CFR 42.30-5(a)(2)): … 36°N do 25°W, loksodroma do przylądka Toriñana.', 'ICLL 1966, Annex II, Zone II (46 CFR 42.30-5(a)(2)): … 36°N to 25°W, rhumb line to Cape Toriñana.'),
       ('Linia zimowa 1.11–31.03, letnia 1.04–31.10.', 'Winter load line 1 Nov–31 Mar, summer 1 Apr–31 Oct.'), Z2_SEAS,
       ('Zima 1.11–31.03; lato 1.04–31.10.', 'Winter 1 Nov–31 Mar; summer 1 Apr–31 Oct.'),
       {**NAMED_UNC, **bi('extent_note', 'Wschodnia granica strefy II nie jest w konwencji opisana; na mapie do 45°E (granica Etapu 2).', 'The convention gives no eastern limit of Zone II; mapped up to 45°E (Stage 2 extent).')}),
    ll('ll-summer-atl', summer_atl, summer_atl, ('Strefa letnia (Atlantyk: Portugalia, Maroko, Azory, Madera)', 'Summer zone (Atlantic: Portugal, Morocco, Azores, Madeira)'),
       ('Strefa letnia', 'Summer zone'), ('ICLL 1966, zał. II – pozostałe obszary (46 CFR 42.30-25).', 'ICLL 1966, Annex II – remaining areas (46 CFR 42.30-25).'),
       ('Linia letnia przez cały rok.', 'Summer load line all year.'), {'all': season(('01-01', '12-31', 'S'))}, ('Cały rok.', 'All year.'), NAMED_UNC),
    ll('ll-tropical', unary_union([tropical, tropical_red]), unary_union([tropical, red_calc.intersection(box(*STAGE2))]),
       ('Strefa tropikalna (Kanary, Sahara Zach.; Morze Czerwone)', 'Tropical zone (Canaries, Western Sahara; Red Sea)'), ('Strefa tropikalna', 'Tropical zone'),
       ('ICLL 1966, zał. II: południk 20°W do 30°N, równoleżnik 30°N do wybrzeża Afryki (46 CFR 42.30-15(a)); Kanał Sueski, Morze Czerwone i Zatoka Adeńska (42.30-15(c)(1)).',
        'ICLL 1966, Annex II: meridian 20°W to 30°N, parallel 30°N to the coast of Africa (46 CFR 42.30-15(a)); Suez Canal, Red Sea and Gulf of Aden (42.30-15(c)(1)).'),
       ('Linia tropikalna przez cały rok.', 'Tropical load line all year.'), {'all': season(('01-01', '12-31', 'T'))}, ('Cały rok.', 'All year.')),
    ll('ll-med-winter', med_w, med_w_calc, ('Morze Śródziemne – zimowy obszar sezonowy (≤100 m)', 'Mediterranean – winter seasonal area (≤100 m)'),
       ('Strefa letnia; dla statków ≤100 m zimowy obszar sezonowy', 'Summer zone; for ships ≤100 m a winter seasonal area'),
       ('ICLL 1966, zał. II, morza zamknięte – Morze Śródziemne (46 CFR 42.30-30(c)(1)): 3°E, 40°N, Sardynia, 9°E, Korsyka, loksodroma do przylądka Sicié.',
        'ICLL 1966, Annex II, enclosed seas – Mediterranean (46 CFR 42.30-30(c)(1)): 3°E, 40°N, Sardinia, 9°E, Corsica, rhumb line to Cape Sicié.'),
       ('Statki >100 m: linia letnia cały rok. Statki ≤100 m: zimowa 16.12–15.03, letnia 16.03–15.12.', 'Ships >100 m: summer line all year. Ships ≤100 m: winter 16 Dec–15 Mar, summer 16 Mar–15 Dec.'),
       {'gt100': season(('01-01', '12-31', 'S')), 'le100': season(('12-16', '03-15', 'W'), ('03-16', '12-15', 'S'))},
       ('≤100 m: zima 16.12–15.03.', '≤100 m: winter 16 Dec–15 Mar.'), NAMED_UNC),
    ll('ll-med', med_rest, med_calc.difference(med_w), ('Morze Śródziemne – strefa letnia', 'Mediterranean – summer zone'), ('Strefa letnia (morze zamknięte)', 'Summer zone (enclosed sea)'),
       ('ICLL 1966, zał. II, morza zamknięte – Morze Śródziemne (46 CFR 42.30-30(c)).', 'ICLL 1966, Annex II, enclosed seas – Mediterranean (46 CFR 42.30-30(c)).'),
       ('Linia letnia przez cały rok.', 'Summer load line all year.'), {'all': season(('01-01', '12-31', 'S'))}, ('Cały rok.', 'All year.'),
       bi('uncertain', 'Konwencja nie podaje granic Morza Śródziemnego dla linii ładunkowych; przyjęto granice obszaru specjalnego MARPOL (5°36′W, 41°N).',
          'The convention gives no limits of the Mediterranean for load lines; the MARPOL special area limits (5°36′W, 41°N) are used.')),
    ll('ll-black-winter', black_n, black_calc.intersection(box(26, 44.0, 42, 48)), ('Morze Czarne na północ od 44°N – zimowy obszar sezonowy (≤100 m)', 'Black Sea north of 44°N – winter seasonal area (≤100 m)'),
       ('Strefa letnia; dla statków ≤100 m zimowy obszar sezonowy', 'Summer zone; for ships ≤100 m a winter seasonal area'),
       ('ICLL 1966, zał. II, morza zamknięte – Morze Czarne (46 CFR 42.30-30(b)(1)).', 'ICLL 1966, Annex II, enclosed seas – Black Sea (46 CFR 42.30-30(b)(1)).'),
       ('Statki >100 m: linia letnia cały rok. Statki ≤100 m: zimowa 1.12–28/29.02, letnia 1.03–30.11.', 'Ships >100 m: summer line all year. Ships ≤100 m: winter 1 Dec–28/29 Feb, summer 1 Mar–30 Nov.'),
       {'gt100': season(('01-01', '12-31', 'S')), 'le100': season(('12-01', '02-29', 'W'), ('03-01', '11-30', 'S'))},
       ('≤100 m: zima 1.12–28/29.02.', '≤100 m: winter 1 Dec–28/29 Feb.'), AZOV, region=box(*STAGE2)),
    ll('ll-black', black_s, black_calc.difference(box(26, 44.0, 42, 48)), ('Morze Czarne na południe od 44°N – strefa letnia', 'Black Sea south of 44°N – summer zone'),
       ('Strefa letnia (morze zamknięte)', 'Summer zone (enclosed sea)'), ('ICLL 1966, zał. II, morza zamknięte – Morze Czarne (46 CFR 42.30-30(b)).', 'ICLL 1966, Annex II, enclosed seas – Black Sea (46 CFR 42.30-30(b)).'),
       ('Linia letnia przez cały rok.', 'Summer load line all year.'), {'all': season(('01-01', '12-31', 'S'))}, ('Cały rok.', 'All year.'), region=box(*STAGE2)),
], meta(2, 'europe', S2X, 'Linie ładunkowe: strefy i obszary sezonowe – Europa', 'Load lines: zones and seasonal areas – Europe', excludes=list(STAGE1),
        **bi('missing', 'Brak: Morze Kaspijskie (poza konwencją) i wody na wschód od 45°E. Morze Bałtyckie i Morze Północne – Etap 1.',
             'Not included: Caspian Sea (outside the convention) and waters east of 45°E. Baltic and North Sea – Stage 1.')))

# ============================================================== Stage 3: special areas
gulfs, gulfs_calc = sea((46.0, 21.5, 62.5, 31.0), [extend(rhumb(RAS_AL_HADD, RAS_AL_FASTEH, 16), 0.1, 'Ras al Hadd–Ras al Fasteh')], (52.0, 26.5), 'Gulfs')
aden, aden_calc = sea((42.5, 10.0, 53.5, 16.5), [extend([RAS_SI_ANE, HUSN_MURAD], 0.08, 'Bab el-Mandeb'), extend(rhumb(RAS_ASIR, RAS_FARTAK, 16), 0.12, 'Ras Asir–Ras Fartak')],
                      (48.0, 12.5), 'Gulf of Aden')
antarctic = box(-180, -90, 180, -60)
OMAN = [(dm(59, 48.00), dm(22, 30.00)), (dm(60, 35.73), dm(23, 47.27)), (dm(62, 25.29), dm(22, 40.62)), (dm(63, 22.22), dm(21, 47.40)), (dm(62, 52.41), dm(20, 30.37)),
        (dm(62, 25.97), dm(19, 45.90)), (dm(62, 2.94), dm(18, 49.92)), (dm(61, 5.53), dm(17, 44.36)), (dm(60, 25.62), dm(16, 43.71)), (dm(59, 32.24), dm(16, 3.90)),
        (dm(58, 58.52), dm(15, 15.20)), (dm(58, 10.23), dm(14, 36.93)), (dm(57, 27.03), dm(14, 18.93)), (dm(56, 53.75), dm(14, 11.53)), (dm(56, 19.24), dm(13, 53.80)),
        (dm(55, 54.53), dm(13, 45.86)), (dm(54, 51.42), dm(14, 27.38)), (dm(54, 27.35), dm(14, 40.10)), (dm(54, 8.56), dm(14, 46.21)), (dm(53, 38.33), dm(15, 20.74)),
        (dm(53, 32.07), dm(15, 48.69)), (dm(53, 14.82), dm(16, 23.02))]
oman = Polygon(OMAN).buffer(0)
SAFR = [(dm(17, 50), -dm(31, 14)), (dm(17, 12), -dm(31, 30)), (dm(17, 6), -dm(32, 0)), (dm(16, 52), -dm(32, 32)), (dm(17, 24), -dm(34, 6)), (dm(20, 54), -dm(36, 58)),
        (dm(22, 30), -dm(36, 0)), (dm(22, 54), -dm(35, 14)), (dm(26, 0), -dm(34, 30)), (dm(27, 25), -dm(33, 48)), (dm(27, 12), -dm(33, 27))]
safr = Polygon(SAFR).buffer(0)
# Wider Caribbean: 30°N from Florida east to 77°30'W, rhumb to 20°N 59°W, rhumb to 7°20'N 50°W, rhumb SW to the eastern boundary of French Guiana.
# The end point is where the French Guiana–Brazil border (Natural Earth admin-0, public domain) meets the coast: 4.039°N 51.683°W.
FG_END = (-51.683, 4.039)
WC_LINE = [(-81.6, 30.0), (-dm(77, 30), 30.0), *rhumb((-dm(77, 30), 30.0), (-59.0, 20.0), 32)[1:], *rhumb((-59.0, 20.0), (-50.0, dm(7, 20)), 32)[1:],
           *rhumb((-50.0, dm(7, 20)), FG_END, 16)[1:]]
must_be_land([WC_LINE[0]], 'Florida 30N')
WC_LINE = extend(WC_LINE, 0.1, 'French Guiana')
wc, wc_calc = sea((-98.5, 0.0, -45.0, 31.5), [WC_LINE], (-75.0, 15.0), 'Wider Caribbean')
assert not wc.contains(Point(-85.0, 10.0)) and not wc.contains(Point(-70.0, 35.0)), 'Wider Caribbean leaks'
GULF_DEF = bi('boundary', 'Obszar morski na północny zachód od loksodromy Ras al Hadd (22°30′N 59°48′E) – Ras al Fasteh (25°04′N 61°25′E).',
              'The sea area north-west of the rhumb line between Ras al Hadd (22°30′N 59°48′E) and Ras al Fasteh (25°04′N 61°25′E).')
RED_DEF = bi('boundary', 'Morze Czerwone właściwe z zatokami Sueską i Akaba; na południu loksodroma Ras si Ane (12°28,5′N 43°19,6′E) – Husn Murad (12°40,4′N 43°30,2′E).',
             'The Red Sea proper including the Gulfs of Suez and Aqaba, bounded at the south by the rhumb line between Ras si Ane (12°28.5′N 43°19.6′E) and Husn Murad (12°40.4′N 43°30.2′E).')
RED_UNC = bi('uncertain', 'W 33 CFR 151.06(a)(4) Ras si Ane ma 12°8,5′N, w (a)(6) 12°28,5′N; przyjęto 12°28,5′N (leży na linii brzegowej). Do weryfikacji w tekście MARPOL.',
             '33 CFR 151.06(a)(4) gives Ras si Ane at 12°8.5′N, (a)(6) at 12°28.5′N; 12°28.5′N is used (it lies on the coastline). To be verified against the MARPOL text.')
ADEN_DEF = bi('boundary', 'Część Zatoki Adeńskiej między Morzem Czerwonym a Morzem Arabskim: na zachodzie loksodroma Ras si Ane – Husn Murad, na wschodzie loksodroma Ras Asir (11°50′N 51°16,9′E) – Ras Fartak (15°35′N 52°13,8′E).',
              'The part of the Gulf of Aden between the Red Sea and the Arabian Sea: to the west the rhumb line Ras si Ane – Husn Murad, to the east the rhumb line Ras Asir (11°50′N 51°16.9′E) – Ras Fartak (15°35′N 52°13.8′E).')
ANT_DEF = bi('boundary', 'Morze na południe od 60°S.', 'The sea south of 60°S.')
OMAN_DEF = bi('boundary', 'Morze w obrębie 22 punktów od 22°30′N 59°48′E do 16°23,02′N 53°14,82′E (33 CFR 151.06(a)(9)).',
              'The sea enclosed by 22 points from 22°30′N 59°48′E to 16°23.02′N 53°14.82′E (33 CFR 151.06(a)(9)).')
SAFR_DEF = bi('boundary', 'Obszar morski w obrębie 11 punktów od 31°14′S 17°50′E do 33°27′S 27°12′E (33 CFR 151.06(a)(10)).',
              'The sea area enclosed by 11 points from 31°14′S 17°50′E to 33°27′S 27°12′E (33 CFR 151.06(a)(10)).')
WC_DEF = bi('boundary', 'Zatoka Meksykańska i Morze Karaibskie z zatokami oraz część Atlantyku w granicach: 30°N od Florydy do 77°30′W, loksodroma do 20°N 59°W, loksodroma do 7°20′N 50°W, loksodroma na SW do wschodniej granicy Gujany Francuskiej.',
            'The Gulf of Mexico and the Caribbean Sea proper including the bays and seas therein, and the part of the Atlantic within: 30°N from Florida to 77°30′W, rhumb line to 20°N 59°W, rhumb line to 7°20′N 50°W, rhumb line south-west to the eastern boundary of French Guiana.')
WC_UNC = bi('uncertain', 'Koniec granicy („wschodnia granica Gujany Francuskiej”) wyznaczono z granicy państw Natural Earth (4,04°N 51,68°W) – do weryfikacji.',
            'The end of the limit ("the eastern boundary of French Guiana") is taken from the Natural Earth country border (4.04°N 51.68°W) – to be verified.')
POLY_NOTE = bi('geometry_note', 'Wielobok z punktów podanych w przepisie minus ląd Natural Earth 1:10m (domena publiczna), uproszczony o ok. 1 km.',
               'Polygon of the points given in the regulation minus Natural Earth 1:10m land (public domain), simplified by about 1 km.')
A1, A5 = ('MARPOL zał. I, prawidło 1.11', 'MARPOL Annex I, regulation 1.11'), ('MARPOL zał. V, prawidło 1', 'MARPOL Annex V, regulation 1')
def basis(b, res):
    return (b[0] + (f'; {res}.' if res else '.'), b[1] + (f'; {res}.' if res else '.'))
S3 = [
    sa('sa-red-1', 'I', red_sea, red_calc, ('Morze Czerwone – obszar specjalny zał. I (olej)', 'Red Sea – Annex I special area (oil)'), basis(A1, 'MEPC.381(80)'),
       ('Od 1.01.2025.', 'Since 1 Jan 2025.'), A1_REQ, RED_DEF, SRC_SA, bi('uncertain', RED_UNC['uncertain_pl'] + ' ' + A1_UNC, RED_UNC['uncertain_en'] + ' ' + A1_UNC_EN)),
    sa('sa-red-5', 'V', red_sea, red_calc, ('Morze Czerwone – obszar specjalny zał. V (odpady)', 'Red Sea – Annex V special area (garbage)'), basis(A5, 'MEPC.382(80)'),
       ('Od 1.01.2025.', 'Since 1 Jan 2025.'), A5_REQ, RED_DEF, [*SRC_SA, *SRC_GARB], RED_UNC),
    sa('sa-gulfs-1', 'I', gulfs, gulfs_calc, ('Obszar Zatok – obszar specjalny zał. I (olej)', 'Gulfs area – Annex I special area (oil)'), basis(A1, 'MEPC.168(56)'),
       ('Od 1.08.2008.', 'Since 1 Aug 2008.'), A1_REQ, GULF_DEF, SRC_SA, bi('uncertain', A1_UNC, A1_UNC_EN)),
    sa('sa-gulfs-5', 'V', gulfs, gulfs_calc, ('Obszar Zatok – obszar specjalny zał. V (odpady)', 'Gulfs area – Annex V special area (garbage)'), basis(A5, 'MEPC.168(56)'),
       ('Od 1.08.2008.', 'Since 1 Aug 2008.'), A5_REQ, GULF_DEF, [*SRC_SA, *SRC_GARB]),
    sa('sa-aden-1', 'I', aden, aden_calc, ('Zatoka Adeńska – obszar specjalny zał. I (olej)', 'Gulf of Aden – Annex I special area (oil)'), basis(A1, 'MEPC.381(80)'),
       ('Od 1.01.2025.', 'Since 1 Jan 2025.'), A1_REQ, ADEN_DEF, SRC_SA, bi('uncertain', RED_UNC['uncertain_pl'] + ' ' + A1_UNC, RED_UNC['uncertain_en'] + ' ' + A1_UNC_EN)),
    sa('sa-antarctic-1', 'I', antarctic, antarctic, ('Antarktyka – obszar specjalny zał. I (olej)', 'Antarctic area – Annex I special area (oil)'), basis(A1, 'MEPC.42(30)'),
       ('Od 17.03.1992.', 'Since 17 Mar 1992.'), A1_REQ, ANT_DEF, SRC_SA, bi('uncertain', A1_UNC, A1_UNC_EN)),
    sa('sa-antarctic-2', 'II', antarctic, antarctic, ('Antarktyka – obszar specjalny zał. II (NLS)', 'Antarctic area – Annex II special area (NLS)'),
       ('MARPOL zał. II, prawidło 13.8.', 'MARPOL Annex II, regulation 13.8.'), ('Data obowiązywania do weryfikacji.', 'Date of effect to be verified.'), A2_REQ, ANT_DEF, [SRC_151],
       bi('uncertain', 'Numer prawidła (13.8) i data obowiązywania do weryfikacji – nie ma ich w tabeli MEPC.1/Circ.778/Rev.5 w odczytanej wersji.',
          'Regulation number (13.8) and date of effect to be verified – not found in the MEPC.1/Circ.778/Rev.5 table as read.')),
    sa('sa-antarctic-5', 'V', antarctic, antarctic, ('Antarktyka – obszar specjalny zał. V (odpady)', 'Antarctic area – Annex V special area (garbage)'), basis(A5, 'MEPC.42(30)'),
       ('Od 17.03.1992.', 'Since 17 Mar 1992.'), A5_REQ, ANT_DEF, [*SRC_SA, *SRC_GARB],
       bi('uncertain', 'W Antarktyce zał. V ma dodatkowe ograniczenia (np. odpady żywnościowe tylko ≥12 Mm od lądu i szelfu lodowego, zakaz wprowadzania drobiu) – sprawdź prawidło 6.2.',
          'Annex V has additional restrictions in the Antarctic (e.g. food waste only ≥12 NM from land or ice shelf, no introduction of poultry) – check regulation 6.2.')),
    sa('sa-oman-1', 'I', oman, oman, ('Obszar Omanu na Morzu Arabskim – obszar specjalny zał. I (olej)', 'Oman area of the Arabian Sea – Annex I special area (oil)'), basis(A1, 'MEPC.117(52)'),
       ('Wymogi jeszcze nie obowiązują.', 'Requirements not yet in effect.'), A1_REQ, OMAN_DEF, SRC_SA, {**bi('uncertain', A1_UNC, A1_UNC_EN), **POLY_NOTE}, not_in_effect=True),
    sa('sa-safr-1', 'I', safr, safr, ('Wody południowej Afryki Południowej – obszar specjalny zał. I (olej)', 'Southern South African waters – Annex I special area (oil)'), basis(A1, 'MEPC.154(55)'),
       ('Od 1.08.2008.', 'Since 1 Aug 2008.'), A1_REQ, SAFR_DEF, SRC_SA, {**bi('uncertain', A1_UNC, A1_UNC_EN), **POLY_NOTE}),
    sa('sa-caribbean-5', 'V', wc, wc_calc, ('Region Szerszych Karaibów – obszar specjalny zał. V (odpady)', 'Wider Caribbean region – Annex V special area (garbage)'), basis(A5, 'MEPC.191(60)'),
       ('Od 1.05.2011.', 'Since 1 May 2011.'), A5_REQ, WC_DEF, [*SRC_SA, *SRC_GARB], WC_UNC),
]
write('stage3/special_areas.geojson', S3, meta(3, 'world', [-180, -90, 180, 90], 'MARPOL: obszary specjalne – świat', 'MARPOL: special areas – world',
      **bi('missing', 'Wszystkie obszary specjalne z MEPC.1/Circ.778/Rev.5 mają geometrię. Zał. II Antarktyka: data do weryfikacji.',
           'All special areas listed in MEPC.1/Circ.778/Rev.5 have a geometry. Annex II Antarctic: date to be verified.')))

# ============================================================== Stage 3: empty layers with a to-do
template('stage3/eca.geojson', meta(3, 'world', [-180, -90, 180, 90], 'ECA – świat (Etap 3)', 'ECA – world (Stage 3)'),
    'Brak geometrii ECA Ameryki Północnej, ECA Morza Karaibskiego USA i ECA Arktyki Kanadyjskiej. Ich granice to setki punktów z dodatku VII zał. VI MARPOL '
    '(MEPC.190(60), MEPC.202(62), MEPC.392(82)); w USA także 40 CFR 1043, dodatki I–II (strona ecfr.gov niedostępna z tego środowiska). Uzupełnij wyłącznie współrzędnymi z tych tekstów.',
    'No geometry for the North American ECA, the United States Caribbean Sea ECA and the Canadian Arctic ECA. Their limits are hundreds of points in MARPOL Annex VI Appendix VII '
    '(MEPC.190(60), MEPC.202(62), MEPC.392(82)); for the US also 40 CFR 1043 Appendices I–II (ecfr.gov not reachable from this environment). Fill only with coordinates from these texts.',
    'MARPOL Annex VI Appendix VII; 40 CFR part 1043 appendices')
template('stage3/loadlines.geojson', meta(3, 'world', [-180, -90, 180, 90], 'Linie ładunkowe – świat (Etap 3)', 'Load lines – world (Stage 3)'),
    'Granice stref poza Europą opisano w zał. II ICLL (46 CFR 42.30-5…-30) parametrami i nazwami miejsc bez współrzędnych: Cape Tres Puntas, Valparaíso, Coquimbo, Santos, '
    'Cape Grim, Bruny Island, Black Rock Point (Stewart Island), Port Darwin, Cape Wessel, Cape York, Wielka Rafa Koralowa, Cape Catoche, Cape San Antonio (Kuba), Hong Kong, Sual, '
    'Sajgon, Cape Kril\'on, Wakkanai, Dall Island, Aden, Berbera. Uzupełnij po ustaleniu ich pozycji z oficjalnych publikacji (np. Sailing Directions, mapy morskie).',
    'Zone limits outside Europe are described in ICLL Annex II (46 CFR 42.30-5…-30) by parallels, meridians and place names without coordinates: Cape Tres Puntas, Valparaíso, Coquimbo, Santos, '
    'Cape Grim, Bruny Island, Black Rock Point (Stewart Island), Port Darwin, Cape Wessel, Cape York, the Great Barrier Reef, Cape Catoche, Cape San Antonio (Cuba), Hong Kong, Sual, '
    'Saigon, Cape Kril\'on, Wakkanai, Dall Island, Aden, Berbera. Fill once their positions are taken from official publications (e.g. Sailing Directions, charts).',
    'ICLL 1966 Annex II; 46 CFR 42.30')

# ============================================================== manifest
idx = json.loads((OUT / 'index.json').read_text())
for key, stage, url, status, ext in [('eca', 2, 'stage2/eca.geojson', 'ok', S2X), ('special_areas', 2, 'stage2/special_areas.geojson', 'ok', [-7.5, 30.0, 42.0, 47.5]),
                                     ('loadlines', 2, 'stage2/loadlines.geojson', 'ok', S2X), ('special_areas', 3, 'stage3/special_areas.geojson', 'ok', [-180, -90, 180, 90]),
                                     ('eca', 3, 'stage3/eca.geojson', 'empty', [-180, -90, 180, 90]), ('loadlines', 3, 'stage3/loadlines.geojson', 'empty', [-180, -90, 180, 90])]:
    lst = idx['layers'][key]
    lst[:] = [e for e in lst if e['url'] != 'data/regzones/' + url]
    e = {'url': 'data/regzones/' + url, 'stage': stage, 'region': 'europe' if stage == 2 else 'world', 'extent': ext, 'status': status}
    if status == 'empty':
        m = json.loads((OUT / url).read_text())['metadata']
        e.update(missing_pl=m['todo_pl'], missing_en=m['todo_en'])
    lst.append(e)
    lst.sort(key=lambda e: (e['stage'], e['url']))
(OUT / 'index.json').write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
