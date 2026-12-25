"""Tier 2 check of the dust model: loss inferred from rooftop electricity, not measured on glass.   python scripts/tier2_dust.py events|srr ROOFTOPS.csv [us]      us: apply the shipped US correction
Rules fixed before looking at results.
events: after 14+ days with under 1 mm of rain each, a wash day (5 mm or more within 3 days). Compare the median of actual/expected on clear days in the 10 days before and after.
        Clear: sunlight at least 60% of the best nearby. 4+ clear days on each side. If the model is right, measured jumps equal modelled jumps (slope 1).
        Controls: fake events 20 days earlier, inside the dry spell; and real data with the modelled dust applied a second time, which must raise the slope by 1.
srr:    RdTools stochastic rate and recovery, the industry method, on the same roofs."""
import sys, warnings; from pathlib import Path; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
R = Path(__file__).parents[1]; T = pd.read_parquet(R / "build/tier2.parquet"); DRY = ("BS", "BW", "CS"); WET = ("CF", "DF")
cell = pd.read_csv(sys.argv[2]).set_index("system_id");
if "us" in sys.argv: sys.path.insert(0, str(R)); from dustcost import learned; T["model"] *= np.exp(T.system_id.map(dict(zip(cell.index, learned.us_weight(cell.lat, cell.lon)))) * np.log(learned.US_FACTOR))
cell = (cell.lat.round().astype(str) + cell.lon.round().astype(str))

def events(d, fake=0, inject=False):
    d = d.set_index("date").asfreq("D"); r = d.rain.fillna(0).values; q = (d.kwh / d.clean).where((d.kwh > 0) & (d.clean > 0)); q = q.where((q / q.median()).between(.2, 3))
    q = q.where(d.ghi >= .6 * d.ghi.rolling(31, center=True, min_periods=10).max()); L = np.log1p(-d.model); y = np.log(q) + (L if inject else 0); out = []; dry = 0; t = 0
    while t < len(d):
        if r[t] < 1: dry += 1; t += 1; continue
        if dry >= 14 + (20 if fake else 0) and r[t:t + 3].max() >= 5:
            e = t - fake; end = e if fake else t + int(np.argmax(r[t:t + 3] >= 5)) + 1; b, a = slice(max(e - 10, 0), e), slice(end, end + 10)
            yb, ya = y.iloc[b].dropna(), y.iloc[a].dropna()
            if len(yb) >= 4 and len(ya) >= 4: out.append((ya.median() - yb.median(), L.reindex(ya.index).median() - L.reindex(yb.index).median(), dry, d.temp.reindex(ya.index).mean() - d.temp.reindex(yb.index).mean()))
        dry = 0; t += 1
    return out

def table(**k):
    x = [(i, c, *e) for (i, c), g in T.groupby(["system_id", "climate"]) for e in events(g.drop(columns=["system_id", "climate"]), **k)]
    x = pd.DataFrame(x, columns="id clim real model dry dtemp".split()); x["cell"] = x.id.map(cell); return x[x.real.abs() < .7]

def stats(x, n=1000):
    codes, u = pd.factorize(x.cell); M, Y = x.model.values, x.real.values; idx = [np.flatnonzero(codes == c) for c in range(len(u))]; rng = np.random.default_rng(0)
    def f(k): m, y = M[k], Y[k]; return y.mean(), m.mean(), np.polyfit(m, y, 1)[0], np.median(y)
    b = np.array([f(np.concatenate([idx[c] for c in rng.integers(0, len(u), len(u))])) for _ in range(n)]); a = f(np.arange(len(x))); lo, hi = np.percentile(b, [5, 95], axis=0)
    return f"{len(x):4d} events, {x.id.nunique():3d} roofs, {len(u):3d} areas | measured jump {a[0]:+.1%} ({lo[0]:+.1%} to {hi[0]:+.1%}), median {a[3]:+.1%} | modelled {a[1]:+.1%} | slope {a[2]:.2f} ({lo[2]:.2f} to {hi[2]:.2f})"

if sys.argv[1] == "events":
    E = table(); F = table(fake=20); J = table(inject=True); E.to_csv(R / "build/tier2_events.csv", index=False)
    for n, c in (("dry climates", DRY), ("wet climates", WET)): print(n, "\n  real rain    ", stats(E[E.clim.isin(c)]), "\n  fake rain    ", stats(F[F.clim.isin(c)]), "\n  dust added   ", stats(J[J.clim.isin(c)]))
    D = E[E.clim.isin(DRY)]; print("dry, by days without rain"); print(D.groupby(pd.cut(D.dry, [13, 30, 60, 120, 400]))[["real", "model", "dtemp"]].mean().join(D.groupby(pd.cut(D.dry, [13, 30, 60, 120, 400])).size().rename("n")).round(3).to_string())
else:
    from concurrent.futures import ProcessPoolExecutor; from rdtools.soiling import soiling_srr
    def one(a):
        i, c, g, add = a; g = g.set_index("date").asfreq("D"); q = g.kwh / g.clean * (1 - add * g.model); q = q.where((q / q.median()).between(.2, 2)); g = g.assign(q=q / q.median()); np.random.seed(0)
        idx = pd.DatetimeIndex(g.index, freq="D").tz_localize("UTC")
        try: s = soiling_srr(pd.Series(g.q.values, idx).asfreq("D"), pd.Series(g.ghi.values, idx).asfreq("D"), reps=100)[0]; return i, c, add, 1 - s, float((g.model * g.ghi).sum() / g.ghi.sum())
        except Exception as e: return i, c, add, np.nan, type(e).__name__
    ids = T.groupby(["system_id", "climate"]); rng = np.random.default_rng(0); K = list(ids.groups); pick = [K[n] for n in rng.permutation(len(K))]; dry = [k for k in pick if k[1] in DRY][:60]; wet = [k for k in pick if k[1] in WET][:60]
    J = [(i, c, ids.get_group((i, c)).drop(columns=["system_id", "climate"]), a) for i, c in dry + wet for a in ((0, 1) if c in DRY else (0,))]
    with ProcessPoolExecutor(4) as p: S = pd.DataFrame(p.map(one, J), columns="id clim added srr model".split())
    S["group"] = np.where(S.clim.isin(DRY), "dry", "wet"); print(S.groupby(["group", "added"]).srr.agg(["size", "count", "median", lambda v: v.quantile(.25), lambda v: v.quantile(.75)]).round(3)); ok = S[S.srr.notna()]; print("model loss, same roofs:", pd.to_numeric(ok.model).groupby(ok.group).median().round(3).to_dict()); print(S.model[S.srr.isna()].value_counts().to_dict()); S.to_csv(R / "build/tier2_srr.csv", index=False)
