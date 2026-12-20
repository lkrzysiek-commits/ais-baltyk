#!/usr/bin/env python3
"""Builds the distance-based layers for the whole world in 15° x 15° tiles:

  D  BWM regulation B-4.1: >=200 NM from nearest land and >=200 m deep; >=50 NM and >=200 m deep
  E  MARPOL Annex V distance bands: 3-12 NM, 12-100 NM, >=100 NM from nearest land

Stage 1 (Baltic + North Sea, tools/build_regzones.py) keeps its own finer files, so every tile
leaves out the Stage 1 extent. Tiles whose centre lies in the Stage 2 extent (Europe) are
written to stage2/tiles/, the rest to stage3/tiles/. The script also rewrites the bwm and
garbage entries of data/regzones/index.json (one entry per tile, loaded from zoom 4).

Method and accuracy
  - Land: Natural Earth 1:10m land + minor islands (public domain).
    3 and 12 NM: land simplified by 0.01° (~1 km); 50, 100 and 200 NM: by 0.05° (~5 km).
  - Distance: buffer in an azimuthal equidistant projection centred on each tile
    (scale error < 0.5 % inside a 15° tile, i.e. < 1 NM at 200 NM).
  - Depth >= 200 m: Natural Earth bathymetry K_200 (generalised; position error several km).
  - Display geometry simplified by 0.01° (garbage) / 0.02° (BWM), coordinates rounded to 0.001°.
  - The regulations measure "nearest land" from the baseline (Annex V reg. 1, BWM reg. 1),
    so the legal distance can be smaller than the distance to the coastline used here.

Run: python3 tools/build_regzones_tiles.py /path/to/natural-earth-vector  (~10-20 min, 4 cores)
"""
import json, sys, pathlib, math
from multiprocessing import Pool
from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union, transform
from shapely import affinity
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'regzones'
NE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'natural-earth-vector') / 'geojson'
NM = 1852.0
STEP = 15
STAGE1 = (-20.0, 46.0, 31.0, 68.0)
STAGE2 = (-35.0, 25.0, 45.0, 82.0)
MINZOOM = 4

def load(name):
    g = json.loads((NE / name).read_text())
    return unary_union([shape(f['geometry']) for f in g['features']])

def wrap(g):
    """Copies of the geometry near the antimeridian, shifted by ±360°, so buffers cross it."""
    e = g.intersection(box(150, -90, 180, 90)); w = g.intersection(box(-180, -90, -150, 90))
    return unary_union([g, affinity.translate(e, -360), affinity.translate(w, 360)])

LAND = LAND_F = LAND_C = DEEP = None
def init():
    global LAND, LAND_F, LAND_C, DEEP
    land = unary_union([load('ne_10m_land.geojson'), load('ne_10m_minor_islands.geojson')])
    LAND = wrap(land)
    LAND_F = wrap(land.simplify(0.01))
    LAND_C = wrap(land.simplify(0.05))
    DEEP = wrap(load('ne_10m_bathymetry_K_200.geojson'))

def rnd(c):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(c[0], 3), round(c[1], 3)]
    return [rnd(x) for x in c]

def tidy(g, tol, region):
    g = g.intersection(region).simplify(tol, preserve_topology=True).buffer(0)
    polys = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.0005]
    return unary_union(polys) if polys else None

def tile(args):
    x0, y0 = args
    tb = box(x0, y0, x0 + STEP, y0 + STEP)
    region = tb.difference(box(*STAGE1))
    if region.is_empty:
        return None
    lt = LAND.intersection(tb.buffer(0.01))
    water = region.difference(lt)
    if water.area < 1e-4:
        return None
    cy = y0 + STEP / 2
    aeqd = f'+proj=aeqd +lat_0={cy} +lon_0={x0 + STEP / 2} +units=m +datum=WGS84'
    fwd = Transformer.from_crs(4326, aeqd, always_xy=True).transform
    inv = Transformer.from_crs(aeqd, 4326, always_xy=True).transform
    def near(land, nm):
        dlat = nm * NM / 111000 + 0.5
        lat_far = min(89.9, max(abs(y0), abs(y0 + STEP)) + dlat)
        dlon = min(200, dlat / max(math.cos(math.radians(lat_far)), 0.02))
        sub = land.intersection(box(x0 - dlon, max(-90, y0 - dlat), x0 + STEP + dlon, min(90, y0 + STEP + dlat)))
        if sub.is_empty:
            return sub
        z = transform(inv, transform(fwd, sub).buffer(nm * NM, 8))
        return z.buffer(0)
    far = {nm: region.difference(near(LAND_F if nm <= 12 else LAND_C, nm)) for nm in (3, 12, 50, 100, 200)}
    deep = DEEP.intersection(region)
    out = {'garbage': [], 'bwm': []}
    for gid, geom, band in (('garb-3-12', far[3].difference(far[12]), 3), ('garb-12-100', far[12].difference(far[100]), 12), ('garb-100', far[100], 100)):
        g = tidy(geom.difference(lt), 0.01, region)
        if g is not None:
            out['garbage'].append((gid, band, g))
    b200 = far[200].intersection(deep)
    for gid, geom in (('bwm-b41-200', b200), ('bwm-b41-50', far[50].intersection(deep).difference(b200))):
        g = tidy(geom, 0.02, region)
        if g is not None:
            out['bwm'].append((gid, None, g))
    stage = 2 if (STAGE2[0] <= x0 + STEP / 2 <= STAGE2[2] and STAGE2[1] <= cy <= STAGE2[3]) else 3
    res = {}
    for layer, feats in out.items():
        res[layer] = (stage, [(gid, band, mapping(g)) for gid, band, g in feats])
    return (x0, y0, res)

def bi(key, pl, en):
    return {key + '_pl': pl, key + '_en': en}

def main():
    meta = json.loads((OUT / 'stage1' / 'garbage.geojson').read_text())
    gprops = {f['properties']['id']: {k: v for k, v in f['properties'].items() if k != 'calc'} for f in meta['features']}
    bprops = {f['properties']['id']: {k: v for k, v in f['properties'].items() if k != 'calc'}
              for f in json.loads((OUT / 'stage1' / 'bwm.geojson').read_text())['features']}
    note = bi('geometry_note',
        'Wyliczone z linii brzegowej Natural Earth 1:10m (z wyspami): ląd uproszczony o ok. 1 km (3 i 12 Mm) lub 5 km (50–200 Mm); '
        'odległość w odwzorowaniu azymutalnym równoodległościowym dla każdego kafla 15° (błąd skali <0,5%). Głębokość ≥200 m: Natural Earth K_200 (uogólniona). '
        'Przepisy liczą „najbliższy ląd” od linii podstawowych, więc rzeczywista odległość może być mniejsza. Dokładność rzędu 2–5 km.',
        'Computed from the Natural Earth 1:10m coastline (with islands): land simplified by about 1 km (3 and 12 NM) or 5 km (50–200 NM); '
        'distance in an azimuthal equidistant projection per 15° tile (scale error <0.5%). Depth ≥200 m: Natural Earth K_200 (generalised). '
        'The regulations measure "nearest land" from the baseline, so the legal distance can be smaller. Accuracy about 2–5 km.')
    common = {k: v for k, v in meta['metadata'].items() if k not in ('stage', 'region', 'extent', 'missing_pl', 'missing_en')}
    jobs = [(x, y) for x in range(-180, 180, STEP) for y in range(-90, 90, STEP)]
    with Pool(4, initializer=init) as pool:
        results = [r for r in pool.imap_unordered(tile, jobs) if r]
    for layer in ('garbage', 'bwm'):
        for s in (2, 3):
            d = OUT / f'stage{s}' / 'tiles'
            d.mkdir(parents=True, exist_ok=True)
            for old in d.glob(f'{layer}_*.geojson'):
                old.unlink()
    entries = {'garbage': [], 'bwm': []}
    total = {'garbage': 0, 'bwm': 0}
    for x0, y0, res in sorted(results):
        for layer, (stage, feats) in res.items():
            props = gprops if layer == 'garbage' else bprops
            fs = []
            for gid, band, g in feats:
                p = {**props[gid], 'tile': True, **note}
                fs.append({'type': 'Feature', 'properties': p, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}})
            name = f'stage{stage}/tiles/{layer}_{x0}_{y0}.geojson'
            ext = [x0, y0, x0 + STEP, y0 + STEP]
            fc = {'type': 'FeatureCollection', 'metadata': {**common, 'stage': stage, 'region': 'europe' if stage == 2 else 'world', 'extent': ext,
                  'excludes': STAGE1, 'generator': 'tools/build_regzones_tiles.py'}, 'features': fs}
            p = OUT / name
            p.write_text(json.dumps(fc, ensure_ascii=False, separators=(',', ':')) + '\n')
            total[layer] += p.stat().st_size
            entries[layer].append({'url': 'data/regzones/' + name, 'stage': stage, 'region': 'europe' if stage == 2 else 'world',
                                   'extent': ext, 'minzoom': MINZOOM, 'status': 'ok', 'tile': True})
    idx = json.loads((OUT / 'index.json').read_text())
    for layer in ('garbage', 'bwm'):
        keep = [e for e in idx['layers'][layer] if e['stage'] == 1]
        idx['layers'][layer] = keep + entries[layer]
        print(layer, len(entries[layer]), 'tiles', round(total[layer] / 1e6, 1), 'MB')
    (OUT / 'index.json').write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n')

if __name__ == '__main__':
    main()
