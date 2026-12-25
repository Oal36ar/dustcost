"""Download real solar plants from the public PVDAQ archive (US Department of Energy, no key).
    python scripts/fetch_plants.py OUT rooftops|metered
Rooftops: 300 drawn at random (seed 0) from fixed systems that pass PVDAQ's quality check, with 3+ years of data and a known tilt, direction and size.
The first 10 are for debugging; the other 290 are the test."""
import sys, io, re, csv, json, urllib.request, urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
B = "https://oedi-data-lake.s3.amazonaws.com/"; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
def get(k):
    for i in range(4):
        try: return urllib.request.urlopen(B + urllib.parse.quote(k, safe="?=&/%-_."), timeout=60).read()
        except Exception as e: err = e
    raise err
def keys(p): return re.findall(r"<Key>(.*?)</Key>", get(f"?list-type=2&prefix={p}").decode())
num = lambda x: float(x) if x not in ("", None) else np.nan
sysf = out / "systems.csv"
if not sysf.exists(): sysf.write_bytes(get("pvdaq/csv/systems_20250729.csv"))
S = list(csv.DictReader(open(sysf, encoding="utf-8-sig")))

if sys.argv[2] == "rooftops":
    ok = [s for s in S if s["qa_status"] == "pass" and s["tracking"] == "fixed" and num(s["years"]) >= 3 and s["tilt"] and s["azimuth"] and num(s["dc_capacity_kW"]) > 0 and s["latitude"]]
    ok.sort(key=lambda s: int(s["system_id"])); pick = [ok[i] for i in np.random.default_rng(0).permutation(len(ok))[:300]]
    def one(a):
        n, s = a; i = s["system_id"]; ks = keys(f"pvdaq/csv/pvdata/system_id={i}/")
        full = [k for k in ks if re.search(r"_(\d{4})0101_(?:\1)1231", k)][:2]; r = []                 # first two full calendar years: least ageing
        for k in full:
            d = pd.read_csv(io.BytesIO(get(k)), index_col=0, parse_dates=True); e = [c for c in d if "energy" in c and "daily_sum" in c]
            if e: r.append(pd.DataFrame(dict(system_id=i, date=d.index, kwh=d[e].sum(axis=1, min_count=len(e)).values)))
        try: s["started"] = json.loads(get(f"pvdaq/csv/system_metadata/{i}_system_metadata.json"))["System"].get("started_on", "")[:10]
        except Exception: s["started"] = ""
        return n, s, (pd.concat(r) if r else None)
    with ThreadPoolExecutor(24) as p: R = list(p.map(one, enumerate(pick)))
    pd.concat([r for *_, r in R if r is not None]).to_csv(out / "rooftop_daily.csv", index=False)
    pd.DataFrame([dict(system_id=s["system_id"], split="debug" if n < 10 else "test", lat=s["latitude"], lon=s["longitude"], kwp=s["dc_capacity_kW"], tilt=s["tilt"],
                       azimuth=s["azimuth"], type=s["type"], climate=s["kg_climate"], first=s["first_timestamp"], started=s["started"], has_data=r is not None) for n, s, r in R]).to_csv(out / "rooftops.csv", index=False)
    print(len(ok), "eligible;", sum(r is not None for *_, r in R), "of 300 with daily energy for a full year")
else:
    P = "pvdaq/2023-solar-data-prize/"
    for f in ("2107_OEDI/data/2107_meter_15m_data", "2107_OEDI/data/2107_meter_15m_data_2024", "2107_OEDI/data/2107_meter_15m_data_2025", "2107_OEDI/data/2107_irradiance_data",
              "9068_OEDI/data/9068_ac_power_data", "9068_OEDI/data/9068_irradiance_data", "9069_OEDI/data/9069_meter_data", "9069_OEDI/data/9069_irradiance_data"):
        q = out / (f.split("/")[-1] + ".csv")
        if not q.exists(): q.write_bytes(get(P + f + ".csv")); print(q.name, q.stat().st_size // 10**6, "MB", flush=True)
    for i in ("14200", "14201"):
        for y in (2021, 2022):
            q = out / f"{i}_{y}.csv"
            if not q.exists(): q.write_bytes(get(f"pvdaq/csv/pvdata/system_id={i}/year={y}/{i}_all_channels_{y}0101_{y}1231.csv")); print(q.name, flush=True)
