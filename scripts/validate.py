"""Model vs field-measured dry-period soiling rates. Rule: every sited %/day rate in measured_soiling.csv that is a mean
(not a peak/bound), season matched where the source gives one. Model rate = average loss after 14 rain-free days / 14."""
import sys, os, csv; sys.argv[1:] = sys.argv[1:] or ["../dustcost_data", "build"]; sys.path[:0] = [os.path.dirname(__file__), "."]
import numpy as np, dustcost as dc
from build_grid import load, mon, daily_dust
R = list(csv.DictReader(open("data/validation_sites.csv"))); la, lo = (np.array([float(r[k]) for r in R]) for k in ("lat", "lon"))
p25, p10, rain, poa, tilt = load(la, lo); dust = daily_dust(p25, p10, tilt); obs = np.array([float(r["measured_pct_per_day"]) for r in R])
def model(f):
    c = np.cumsum(np.vstack([np.zeros(len(la)), dust * f]), 0); l = dc.hsu_loss(c[14:] - c[:-14]) / 14 * 100; out = []
    for i, r in enumerate(R):
        a, b = (int(v) - 1 for v in r["months"].split("-")); m = mon[:len(l)]; k = (m >= a) & (m <= b) if a <= b else (m >= a) | (m <= b); out.append(l[k, i].mean())
    return np.array(out)
G = np.geomspace(.3, 8, 60); M = np.array([model(f) for f in G]); err = np.log(M / obs); names = [r["site"].split(" (")[0] for r in R]; u = sorted(set(names))
W = np.array([1 / names.count(n) for n in names])                          # each place counts once
fit = lambda w: G[((err ** 2) * w).sum(1).argmin()]
base = model(1.); f = fit(W); loo = np.array([err[np.where(G == fit(W * (np.array(names) != n)))[0][0], i] for i, n in enumerate(names)])
cal = model(f)
print(f"{'site':28s} measured  raw model  calibrated  (%/day)");
for r, o, b, c in zip(R, obs, base, cal): print(f"{r['site']:28s} {o:8.2f} {b:10.2f} {c:11.2f}")
s = lambda e: np.exp(np.sqrt((W * e ** 2).sum() / W.sum())); site = np.array([loo[[k for k, n in enumerate(names) if n == v]].mean() for v in u])
print(f"\nplaces {len(u)}; raw typical error x/{s(np.log(base/obs)):.2f}, raw bias x{np.exp((W*np.log(base/obs)).sum()/W.sum()):.2f}")
print(f"best dust multiplier {f:.2f}; leave-one-place-out typical error x/{s(loo):.2f}; within 2x at {np.mean(np.abs(site) < np.log(2)):.0%} of places; log-correlation {np.corrcoef(np.log(cal), np.log(obs))[0,1]:.2f}")
print("constant-guess (geometric mean, leave-one-out) typical error x/%.2f" % s(np.array([np.log(np.exp((W*np.log(obs)*(np.array(names)!=n)).sum()/(W*(np.array(names)!=n)).sum())/o) for n,o in zip(names,obs)])))
