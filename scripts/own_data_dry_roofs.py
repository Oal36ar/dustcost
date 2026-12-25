"""owndata.py on real roofs in dry US climates, nothing added: does the fitted recovery after rain match the measured one?   usage: own_data_dry_roofs.py even|odd SHARD/OF OUT.json
Dust is the calendar-day average (these records are before 2022). An event is 5+ mm of rain after 21+ days with less than 1 mm. Jump: middle ratio in the 24 days after against the 14 days before, clear days only."""
import sys, json, warnings; warnings.filterwarnings("ignore"); from pathlib import Path; H = Path(__file__).parents[1]; sys.path.insert(0, str(H))
import numpy as np, pandas as pd; from dustcost import owndata as od
T = pd.read_parquet(H / "build/tier2.parquet"); T = T[T.climate.isin(["BS", "BW", "CS"])]; ids = [i for i in sorted(T.system_id.unique()) if (i % 2 == 0) == (sys.argv[1] == "even")]; a, of = map(int, sys.argv[2].split("/")); out = []
def jump(x, ok, i): B, A = (k[ok[k]] for k in (np.arange(i - 14, i), np.arange(i + 1, i + 25))); return None if min(len(A), len(B)) < 4 else float(np.median(x[A]) / np.median(x[B]) - 1)
for i in ids[a::of]:
    g = T[T.system_id == i].set_index("date").asfreq("D"); rain, e, m = np.nan_to_num(g.rain.values), g.clean.values, np.nan_to_num(g.model.values)
    dust = np.full(len(g), .003)                                    # shape only; its size comes from the corrected global estimate below
    prior = max(float(np.nanmean(g.model)) * .2, 1e-4)              # .2: the US correction (dustcost/learned.py)
    try: k = od.match_yearly(np.tile(dust, 2), np.tile(rain, 2), prior); f = od.fit(g.kwh.values, e, dust, rain, k, .63, None, (dust[:365], rain[:365]), g.index.dayofyear.values)
    except ValueError: continue
    q = g.kwh.values / np.where(e > 0, e, np.nan); top = pd.Series(e).rolling(31, center=True, min_periods=5).max().values; ok = f["ok"] & (e > .8 * top); fit, pre = 1 - f["loss"] @ f["p"], 1 - f["prior"].mean(1); dry = 0
    for j, x in enumerate(rain):
        if x >= 5 and dry >= 21 and 15 < j < len(g) - 26 and (z := jump(q, ok, j)) is not None: out.append(dict(roof=int(i), dry=dry, real=z, fit=jump(fit, ok, j), prior=jump(pre, ok, j)))
        dry = 0 if x >= 1 else dry + 1
json.dump(out, open(sys.argv[3], "w"))
