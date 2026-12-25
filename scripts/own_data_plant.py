"""owndata.py on a real metered plant: Arbuckle, California, 893 kW, never washed as far as we know.   usage: own_data_plant.py DATA_DIR START END satellite|sensor
Compares yearly dust loss with RdTools, and the fitted jump after rain with the measured one."""
import sys, warnings; warnings.filterwarnings("ignore"); from pathlib import Path; sys.path.insert(0, str(Path(__file__).parents[1]))
import numpy as np, pandas as pd; from dustcost import owndata as od
D, a, b, sun = Path(sys.argv[1]), *sys.argv[2:5]
def days(files, lo, hi, step):
    x = pd.concat([pd.read_csv(D / f, index_col=0, parse_dates=True).iloc[:, 0] for f in files]).sort_index(); x = x.where(x.between(lo, hi)); x = x[~x.index.duplicated()]; g = x.resample("D"); return (g.mean() * 24).where(g.count() >= .95 * 1440 / step)[a:b]
y = days(["2107_meter_15m_data.csv", "2107_meter_15m_data_2025.csv"], -50, 800, 15); d = pd.DataFrame(dict(date=y.index.strftime("%Y-%m-%d"), kwh=y.values))
if sun == "sensor": d["irradiance"] = (days(["2107_irradiance_data.csv"], -20, 1500, 5) / 1000).reindex(y.index).values
r = od.analyse(d.to_csv(index=False), 38.996, -122.134, 893, tilt=25, azimuth=180); q = lambda v: f"{v[1]:.1%} ({v[0]:.1%} to {v[2]:.1%})"
from rdtools.soiling import soiling_srr; ix = pd.DatetimeIndex(r["date"], freq="D").tz_localize("UTC"); w = pd.Series(np.nan_to_num(r["ratio"], nan=0) * 0 + 1, ix); s = pd.Series(r["ratio"] / np.nanmedian(r["ratio"]), ix)
try: np.random.seed(0); z = soiling_srr(s, w, reps=200, confidence_level=80, precipitation_daily=pd.Series(r["rain"], ix), precip_threshold=5., clean_criterion="precip_or_shift", method="half_norm_clean"); rd = q((1 - z[1][1], 1 - z[0], 1 - z[1][0]))
except Exception as e: rd = f"no answer ({type(e).__name__})"
dry = 0; J = []
for i, x in enumerate(r["rain"]):
    if x >= 5 and dry >= 30 and 15 < i < len(s) - 25:
        B, A = np.arange(i - 14, i), np.arange(i + 1, i + 25); B, A = (k[r["ok"][k]] for k in (B, A))
        if len(A) > 4 and len(B) > 4: m = r["daily"][:, 1]; J.append((np.nanmedian(r["ratio"][A]) / np.nanmedian(r["ratio"][B]) - 1, (1 - m[A]).mean() / (1 - m[B]).mean() - 1))
    dry = 0 if x >= 1 else dry + 1
J = np.array(J); mo = pd.Series(r["daily"][:, 1], ix.month).groupby(level=0).mean()
print(f"{a} to {b}, {sun}: {r['days']} days | own data {q(r['share'])} | global only {q(r['before'])} | RdTools {rd}\n   after 30+ dry days, {len(J)} rains: measured jump", f"{J[:, 0].mean():+.1%}, fitted {J[:, 1].mean():+.1%}" if len(J) else "none", "| by month %", (mo * 100).round(1).to_dict(), "| size", round(r["size"], 2), r["notes"])
