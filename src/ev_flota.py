"""Monthly DGT registration microdata (fixed width, spec MATRABA) → registrations per municipality and month.

Counts only private owners (PERSONA_FISICA_JURIDICA = 'D') so that rental and fleet companies, which
register thousands of cars at their head office, do not distort where electric cars actually live.
Usage: python ev_flota.py <dir with m{YYYYMM}.zip> <out parquet>
"""
import sys, pathlib, zipfile, io, itertools, re
import pandas as pd

W = [8, 1, 8, 30, 22, 1, 21, 2, 1, 5, 6, 6, 6, 3, 2, 2, 2, 2, 24, 2, 2, 1, 8, 5, 8, 1, 1, 9, 3, 5, 30, 7, 3, 5,
     1, 1, 1, 1, 1, 1, 11, 25, 25, 35, 70, 6, 6, 4, 4, 3, 8, 4, 4, 4, 6]
OFF = [0] + list(itertools.accumulate(W))
fld = lambda line, i: line[OFF[i - 1]:OFF[i]].strip()   # 1-based field number as in the spec

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = []
for z in sorted(src.glob("m*.zip")):
    ym = re.search(r"m(\d{6})", z.name).group(1)
    try:
        zf = zipfile.ZipFile(z)
    except zipfile.BadZipFile:
        print("· fichero no válido", z.name); continue
    name = zf.namelist()[0]
    cnt = {}
    with io.TextIOWrapper(zf.open(name), encoding="latin-1") as fh:
        next(fh)
        for line in fh:
            if fld(line, 27) != "D" or fld(line, 22) != "1":      # private owner, new registration
                continue
            mun = fld(line, 30)
            if len(mun) != 5:
                continue
            ev = fld(line, 54)
            tur = fld(line, 8) == "40"                             # passenger car
            k = cnt.setdefault(mun, [0, 0, 0])
            k[0] += tur; k[1] += ev == "BEV"; k[2] += ev in ("PHEV", "REEV")
    rows += [(ym, m, *v) for m, v in cnt.items()]
    print("·", ym, sum(v[1] for v in cnt.values()), "BEV de particulares")
df = pd.DataFrame(rows, columns=["yyyymm", "cumun", "turismos", "bev", "phev"])
out.parent.mkdir(parents=True, exist_ok=True)
df.to_parquet(out, index=False)
print("· guardado", out, df.shape)
