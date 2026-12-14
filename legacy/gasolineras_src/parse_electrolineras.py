"""Parse DATEX II charging-site snapshots (DGT NAP, source MITERD/REVE) into one Parquet per snapshot.

One row per site: id, name, operator, lat, lon, municipality, province, number of charging points,
max power (kW) and number of points >= 50 kW. Usage: python parse_electrolineras.py <dir with xml>
"""
import sys, pathlib, re
import xml.etree.ElementTree as ET
import pandas as pd

NS = {"egi": "http://datex2.eu/schema/3/energyInfrastructure", "fac": "http://datex2.eu/schema/3/facilities",
      "com": "http://datex2.eu/schema/3/common", "loc": "http://datex2.eu/schema/3/locationReferencing",
      "locx": "http://datex2.eu/schema/3/locationExtension"}
SITE = "{%s}energyInfrastructureSite" % NS["egi"]


def txt(el, path):
    x = el.find(path, NS)
    return x.text.strip() if x is not None and x.text else None


def parse(path):
    rows = []
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag != SITE:
            continue
        lines = [t.text or "" for t in el.findall(".//locx:addressLine//com:value", NS)]
        get = lambda k: next((l.split(":", 1)[1].strip() for l in lines if l.startswith(k + ":")), None)
        pts = el.findall(".//egi:refillPoint", NS)
        powers = []
        for p in pts:
            ws = [float(x.text) for x in p.findall(".//egi:maxPowerAtSocket", NS) if x.text]
            powers.append(max(ws) / 1000 if ws else 0.0)
        rows.append({
            "id": el.get("id"), "nombre": txt(el, "fac:name/com:values/com:value"),
            "operador": txt(el, "fac:operator/fac:name/com:values/com:value"),
            "lat": float(txt(el, ".//loc:latitude") or "nan"), "lon": float(txt(el, ".//loc:longitude") or "nan"),
            "municipio": get("Municipio"), "provincia": get("Provincia"),
            "tipo_sitio": txt(el, "egi:typeOfSite"), "actualizado": txt(el, "fac:lastUpdated"),
            "n_puntos": len(pts), "kw_max": max(powers) if powers else 0.0,
            "n_rapidos": sum(w >= 50 for w in powers),
        })
        el.clear()
    return pd.DataFrame(rows)


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.glob("electrolineras_2*.xml")):
        ts = re.search(r"_(\d{8})", f.name).group(1)
        df = parse(f)
        df.to_parquet(out / f"electrolineras_{ts}.parquet", index=False)
        print(f"· {ts}: {len(df)} sitios, {df.n_puntos.sum()} puntos, {int((df.kw_max >= 50).sum())} sitios con carga rápida")
