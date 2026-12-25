"""Known-answer test for owndata.py.   usage: own_data_check.py DATA_DIR ROOFTOPS.csv dev|test CASES SHARD/OF OUT.json
Real daily output of real US roofs in WET climates (little dust of their own) supplies the noise. On top goes a dust loss we know, made from the real dust and rain of a dusty place.
The truth is made with rules the model does not know: dust lands unevenly from day to day, any rain threshold from 1 to 15 mm, rain removes 50 to 100%, and hand washing 85 to 100%. Its strength is drawn from the global model's own uncertainty.
SPLIT may end in "-hard": the satellites then miss 30% of rain days, misjudge the amount of the rest, and drift from the true dust by about 1.6x for weeks at a time.
dev: roofs and places used to set the constants. test: other roofs and other places, scored once."""
import sys, os, json, warnings; warnings.filterwarnings("ignore"); H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H + "/..", H]
D, ROOFS, SPLIT, CASES, SH, OUT = sys.argv[1:7]; HARD = SPLIT.endswith("-hard"); SPLIT = SPLIT.split("-")[0]; sys.argv = ["x", D, "/tmp"]
import numpy as np, pandas as pd, dustcost as dc; from dustcost import owndata as od, learned; from build_grid import load, near, doy; from features import climate; from dustcost.model import hsu_loss, daily_dust
PLACES = dict(dev="Doha 25.3 51.4,Cairo 30.05 31.2,Niamey 13.5 2.1,Pretoria -25.75 28.28,Lahore 31.5 74.3,Santiago -33.4 -70.7,Accra 5.6 -.2", test="AbuDhabi 24.45 54.38,Riyadh 24.7 46.7,Dakar 14.7 -17.4,Khartoum 15.5 32.6,Nairobi -1.29 36.8,Jodhpur 26.3 73,Lima -12.05 -77,Windhoek -22.6 17.1")[SPLIT].split(",")
name = [p.split()[0] for p in PLACES]; la, lo = (np.array([float(p.split()[i]) for p in PLACES]) for i in (1, 2)); p25, p10, rain, poa, tilt = load(la, lo); dust = daily_dust(p25, p10, tilt); X = climate(p25, p10, rain, la, lo)
c = learned.summarise(*learned.posterior(X, learned.mass_quantiles(dust, rain, poa, (365,), phases=2, thin=3))[:2])[:, :, 0]; psd = np.log(c[2] / c[0]) / 2 / learned.Z90; cap = float(np.median(learned.weights()["cap"]))
base = [od.match_yearly(dust[:, i], rain[:, i], c[1, i], cap=cap) for i in range(len(name))]
T = pd.read_parquet(H + "/../build/tier2.parquet"); T = T[T.climate.isin(["CF", "DF"])]; ids = sorted(T.system_id.unique()); ids = [i for i in ids if (i % 2 == 0) == (SPLIT == "dev")]; G = {i: T[T.system_id == i].set_index("date").asfreq("D") for i in ids}
def rdtools(q, w, idx, rain, cl):
    from rdtools.soiling import soiling_srr; ix = pd.DatetimeIndex(idx, freq="D").tz_localize("UTC"); s = pd.Series(q / np.nanmedian(q), ix)
    try: np.random.seed(0); r = soiling_srr(s, pd.Series(np.nan_to_num(w), ix), reps=60, confidence_level=80, precipitation_daily=pd.Series(np.where(cl, 50., rain), ix), precip_threshold=5., clean_criterion="precip_or_shift", method="half_norm_clean"); return 1 - r[1][1], 1 - r[0], 1 - r[1][0]      # low, middle, high, like every other range here
    except Exception: return None
a, of = map(int, SH.split("/")); out = []
for n in range(a, int(CASES), of):
    rng = np.random.default_rng(1000 * (SPLIT == "test") + int(os.environ.get("SEED", 0)) + n); i = ids[rng.integers(len(ids))]; j = rng.integers(len(name)); g = G[i]; days = int([90, 180, 365, 730][n // of % 4]); days = min(days, len(g)); s = rng.integers(0, len(g) - days + 1); g = g.iloc[s:s + days]
    k = np.searchsorted(doy[:365], g.index[0].dayofyear) % 365 + 365 * (0 if days > 366 else rng.integers(0, 2)); ix = np.arange(k, k + days) % len(dust); ib = np.arange(k - 365, k) % len(dust); du, ra = dust[:, j], rain[:, j]
    every = [0, 30, 60, 120][rng.integers(4)]; cl = np.zeros(days, bool); cl[rng.integers(0, every) if every else 0::every or days + 1] = True; cl[0] &= bool(every)
    z = rng.normal(); th = np.exp(rng.uniform(0, np.log(15))); keep = rng.uniform(0, .5); hand = rng.uniform(0, .15); land = rng.gamma(2, .5, 365 + days); m = 0.; tr = np.empty(days); al = np.r_[ib, ix]; seen = np.r_[ra[ib], ra[ix]].copy()
    if HARD:
        u = rng.normal(size=len(al)); v = np.zeros(len(al))
        for t in range(1, len(al)): v[t] = v[t - 1] * np.exp(-1 / 30) + u[t] * (1 - np.exp(-2 / 30)) ** .5
        land = land * np.exp(.5 * v); seen = np.where(rng.random(len(al)) < .3, 0, seen * np.exp(.6 * rng.normal(size=len(al))))
    for t, x in enumerate(al):
        if t >= 365 and cl[t - 365]: m *= hand
        m = (m * keep if ra[x] >= th else m) + base[j] * np.exp(psd[j] * z) * du[x] * land[t]
        if t >= 365: tr[t - 365] = m
    tr = hsu_loss(tr, cap); y = g.kwh.values * (1 - tr); e = g.clean.values
    try: f = od.fit(y, e, du[ix], seen[365:], base[j], psd[j], cl, (du[ib], seen[:365]), g.index.dayofyear.values, cap)
    except ValueError: continue
    w = np.nan_to_num(e); truth = float((tr * w).sum() / w.sum())
    pr = od.lost(dict(loss=f["prior"], p=np.ones(f["prior"].shape[1])), e); r = rdtools(y / np.where(e > 0, e, np.nan), g.ghi.values, g.index, seen[365:], cl) if n % 2 == 0 or SPLIT == "test" else None
    out.append(dict(roof=int(i), place=name[j], days=days, every=every, truth=truth, est=od.lost(f, e).tolist(), prior=pr.tolist(), rd=r and [float(v) for v in r], tried=n % 2 == 0 or SPLIT == "test", end=float(tr[-1]), end_est=od.quantiles(f["loss"][-1], f["p"]).tolist(), noise=f["noise"], drift=f["drift"]))
json.dump(out, open(OUT, "w"))
