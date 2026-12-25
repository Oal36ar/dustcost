"""Does the yield chain predict what real plants produce?   python scripts/validate_chain.py DATA metered|debug|test
Rules fixed before looking at results: published defaults only; a day counts if at least 95% of its readings exist; a year counts with 250+ such days;
days below 10% of the prediction are treated as stopped or snow-covered and left out of the "working days" score, and kept in the "all days" score.
Dust is the v0.2 global model's estimate with rain as the only cleaning."""
import sys, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parents[1]))
from dustcost import chain, weather
D = Path(sys.argv[1]); mode = sys.argv[2]; ROOT = Path(__file__).parents[1]
G = np.load(ROOT / "build/grid.npz"); glat, glon = (G["row"] + 85) * .4 - 90, G["col"] * .4 - 180
def dust(la, lo):
    k = np.argmin((glat - la) ** 2 + (((glon - lo + 180) % 360 - 180) * np.cos(np.radians(la))) ** 2)
    return float(G["curve"].reshape(3, 7, -1)[1, 6, k])

def score(name, s, start, y):
    """y: measured kWh per local day. Returns one row per calendar year."""
    w = weather.hourly(s.lat, s.lon, f"{y.index[0].year - 1}-12-31", f"{y.index[-1].year + 1}-01-01"); d = dust(s.lat, s.lon); rows = []
    for yr, m in y.groupby(y.index.year):
        s.age = max(yr + .5 - start, 0); h = chain.run(w, s, d); e = pd.DataFrame({k: chain.daily(h, s, k) for k in ("clipping", "dust", "tilt")}).reindex(m.index)
        ok = m.notna() & e["dust"].notna() & (e["dust"] > 0)
        if ok.sum() < 250: continue
        m, e = m[ok], e[ok]; up = m >= .1 * e["dust"] / (1 - s.downtime)
        rows.append(dict(name=name, year=yr, days=int(ok.sum()), stopped=int((~up).sum()), measured=m.sum() / s.kwp, clean=e["clipping"][up].sum() / m[up].sum() - 1,
                         working=e["dust"][up].sum() / (1 - s.downtime) / m[up].sum() - 1, all_days=e["dust"].sum() / m.sum() - 1,
                         old=e["tilt"][up].sum() * .8 / m[up].sum() - 1, daily_r=np.corrcoef(m[up], e["dust"][up])[0, 1], dust=d))
    return rows

def days(x, step, shift=0):
    """Power readings (kW) to kWh per day; a day needs 95% of its readings."""
    x = x[~x.index.duplicated()]; x.index = x.index + pd.Timedelta(hours=shift); n = int(24 * 60 / step); g = x.resample("D")
    return (g.mean() * 24).where(g.count() >= .95 * n)

if mode == "metered":
    def load(files, col): return pd.concat([pd.read_csv(D / f, usecols=lambda c: c in ("measured_on", "utc_measured_on") or c in col, index_col=0, parse_dates=True) for f in files]).sort_index()
    J = []
    x = load(["2107_meter_15m_data.csv", "2107_meter_15m_data_2025.csv"], ["meter_revenue_grade_ac_output_meter_149578"]).iloc[:, 0]
    J.append(("Arbuckle, California (fixed)", chain.System(38.996, -122.134, 893, 25, 180, dc_ac=893 / 662), 2017.0, days(x.where(x.between(-50, 800)), 15)))
    x = load(["9068_ac_power_data.csv"], ["meter_ac_power_(kw)_meter_150150"]).iloc[:, 0]
    J.append(("Kersey, Colorado (tracker)", chain.System(40.386, -104.551, 4738, tracking=True, heat=-.0028, dc_ac=4738 / 3820), 2017.6, days(x.where(x.between(-100, 4500)), 5)))
    x = load(["9069_meter_data.csv"], ["meter_1_ac_power_(kw)_meter_151040", "meter_2_ac_power_(kw)_meter_151053"]); x = x.iloc[:, 0].combine_first(x.iloc[:, 1])
    J.append(("Social Circle, Georgia (fixed)", chain.System(33.676, -83.676, 38687, 20, 180, heat=-.0042, dc_ac=38687 / 33000), 2013.97, days(x.where(x.between(-500, 36000)), 5)))
    for i, k, built in ((14200, 1000, 2008.9), (14201, 1340, 2010.5)):                # two 500 kW inverters each
        r = pd.read_csv(D / "systems.csv", dtype=str, encoding="utf-8-sig").set_index("system_id").loc[str(i)]
        x = pd.concat([pd.read_csv(D / f"{i}_{y}.csv", index_col=0, parse_dates=True, low_memory=False) for y in (2021, 2022)]); p = x[[c for c in x if c.startswith("ac_power_inv")]].clip(-50, 2000)
        J.append((f"Cary, North Carolina {i} (tracker)", chain.System(float(r.latitude), float(r.longitude), k, tracking=True, dc_ac=k / 1000), built, days(p.sum(axis=1, min_count=p.shape[1]), 5, -5)))
    R = [r for j in J for r in score(*j)]
else:
    P = pd.read_csv(D / "rooftops.csv"); P = P[(P["split"] == mode) & P["has_data"]]; Y = pd.read_csv(D / "rooftop_daily.csv", parse_dates=["date"])
    def began(p):
        a, b = pd.to_datetime(p.started, errors="coerce"), pd.to_datetime(p.first); a = a if pd.notna(a) and 1990 < a.year and a < b else b   # built, or first reading
        return a.year + a.dayofyear / 365
    def one(p):
        y = Y[Y.system_id == p.system_id].set_index("date")["kwh"]; y = y[~y.index.duplicated()].asfreq("D")
        try: return score(p.system_id, chain.System(p.lat, p.lon, p.kwp, p.tilt, p.azimuth, mount="roof"), began(p), y)
        except Exception as e: return [dict(name=p.system_id, error=repr(e)[:150])]
    with ThreadPoolExecutor(8) as ex: R = [r for q in ex.map(one, P.itertuples()) for r in q]
R = pd.DataFrame(R); R.to_csv(ROOT / f"build/chain_{mode}.csv", index=False)
if "error" in R: print(R["error"].dropna().value_counts()); R = R[R["error"].isna()]
if mode != "test": print(R.round(3).to_string())
A = R.groupby("name")[["clean", "working", "all_days", "old"]].mean()
print(len(A), "systems,", len(R), "system-years"); q = lambda v: f"median {v.median():+.1%}, middle half {v.quantile(.25):+.1%} to {v.quantile(.75):+.1%}, within 10% {(v.abs() < .1).mean():.0%}, within 20% {(v.abs() < .2).mean():.0%}"
for c in A: print(f"{c:9s}", q(A[c]))
if mode == "test":
    t = P.set_index("system_id")["tilt"]; B = A[t.reindex(A.index) >= 5]; print(len(B), "with a believable tilt (5 degrees or more; decided before opening this set)"); print("working  ", q(B["working"])); print("old      ", q(B["old"]))
