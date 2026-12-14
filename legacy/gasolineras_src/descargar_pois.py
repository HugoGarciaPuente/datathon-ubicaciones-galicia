"""Download OSM points of interest for Spain as of past dates (Overpass attic queries), tile by tile.

A single attic query over the whole country times out on the public Overpass server, so the territory is
split into bounding boxes, downloaded two at a time, then merged into data/raw/osm/poi_{date}_a.json
(shops + hotels + land use; poi_{date}_b.json is written empty so comun.load_pois reads one file).

Usage: python descargar_pois.py 2024-01-01 2025-01-01 2025-12-01
"""
import json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pathlib

OSM = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "osm"
TILES = dict(  # (south, west, north, east)
    can=(27.5, -18.3, 29.5, -13.3), bal=(38.5, 1.0, 40.2, 4.5),
    **{f"p{i}{j}": (35.1 + i * 2.95, -9.5 + j * 4.35, 35.1 + (i + 1) * 2.95, -9.5 + (j + 1) * 4.35)
       for i in range(3) for j in range(3)},
)
BODY = ('nwr[shop~"^(supermarket|mall|department_store)$"]({b});nwr[tourism~"^(hotel|motel)$"]({b});'
        'way[landuse~"^(industrial|retail|commercial)$"]({b});')


def fetch(date, name):
    out = OSM / "tiles" / f"poi_{date}_{name}.json"
    if out.exists():
        return name, "cached"
    b = ",".join(str(round(v, 3)) for v in TILES[name])
    q = f'[out:json][timeout:900][date:"{date}T00:00:00Z"];({BODY.format(b=b)});out center tags qt;'
    wait = 30
    for attempt in range(6):
        t0 = time.time()
        try:
            req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                         data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "datathon-location-demo/1.0"})
            raw = urllib.request.urlopen(req, timeout=1000).read()
            d = json.loads(raw)
            if "remark" in d and not d["elements"]:
                raise RuntimeError(d["remark"][:120])
            out.write_bytes(raw)
            return name, f"{len(d['elements'])} elementos en {time.time() - t0:.0f}s"
        except Exception as e:
            print(f"  {date} {name} intento {attempt + 1}: {e}", flush=True)
            time.sleep(wait); wait = min(wait * 2, 480)
    return name, "FALLÓ"


for date in sys.argv[1:]:
    (OSM / "tiles").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as ex:
        for name, msg in ex.map(lambda n: fetch(date, n), TILES):
            print(f"{date} {name}: {msg}", flush=True)
    seen, els = set(), []
    for name in TILES:
        f = OSM / "tiles" / f"poi_{date}_{name}.json"
        if not f.exists():
            print(f"{date}: falta la tesela {name}, no se fusiona", flush=True)
            break
        for e in json.load(open(f, encoding="utf-8"))["elements"]:
            if (e["type"], e["id"]) not in seen:
                seen.add((e["type"], e["id"])); els.append(e)
    else:
        json.dump({"elements": els}, open(OSM / f"poi_{date}_a.json", "w", encoding="utf-8"))
        json.dump({"elements": []}, open(OSM / f"poi_{date}_b.json", "w", encoding="utf-8"))
        print(f"{date}: fusionado, {len(els)} elementos", flush=True)
