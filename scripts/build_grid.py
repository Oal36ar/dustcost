"""Run the engine for every land cell (0.4 deg) and pack results for the web page.  usage: build_grid.py DATA_DIR OUT_DIR"""
import sys, json, base64, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from global_land_mask import globe
import dustcost as dc
from dustcost.model import daily_dust, PR
from dustcost import learned
D, OUT = sys.argv[1], sys.argv[2]
LAT, LON = -90 + .4 * np.arange(451), -180 + .4 * np.arange(900)
LAT0, LAT1 = 85, 406     # rows -56 .. +72
dates = np.arange("2023-01-01", "2026-01-01", dtype="datetime64[D]")
doy = (dates - dates.astype("datetime64[Y]")).astype(int) + 1; mon = dates.astype("datetime64[M]").astype(int) % 12

def near(name, la, lo):
    g = np.load(f"{D}/{name}_grid.npz"); a = np.load(f"{D}/{name}.npy", mmap_mode="r")
    i = np.abs(g["lat"][:, None] - la).argmin(0); dl = np.abs(g["lon"][:, None] - lo); j = np.minimum(dl, 360 - dl).argmin(0)
    x = np.array(a)[:, i, j]; return np.where(x < -90, np.nan, x)

def load(la, lo):
    """Daily inputs for arrays of points: pm25, pm10, rain, poa, tilt."""
    i = np.rint((la + 90) / .4).astype(int); j = np.rint((lo + 180) / .4).astype(int) % 900
    pm = [np.nan_to_num(np.array(np.load(f"{D}/{v}.npy", mmap_mode="r")[:, i, j], "f4"), nan=0) for v in ("pm2_5", "pm10")]
    rain = np.nan_to_num(near("rain", la, lo)); ghi = near("ghi", la, lo) * .024
    ghi = np.where(np.isfinite(ghi), ghi, np.nanmean(ghi, 0)); tilt = dc.default_tilt(la)
    return *pm, rain, dc.plane_of_array(ghi, la, doy, tilt), tilt

def run(a):
    p25, p10, rain, poa, tilt, X, la, lo = a; dust = daily_dust(p25, p10, tilt).astype("f4"); Q = learned.mass_quantiles(dust, rain, poa, dc.INTERVALS, phases=2, thin=3)
    m, v, sup = learned.posterior(X, Q); c = learned.local(learned.summarise(m, v), la, lo); W = learned.weights()          # 10th, 50th, 90th percentile curves
    wash = float(np.exp(np.median(W["lr"]))); f = np.exp(np.median(W["a"]) + np.median(W["b"]) * X[:, 0]); cap = float(np.median(W["cap"]))
    s = np.mean([dc.simulate(dust, rain, 365, p, rain_mm=wash, factor=f, cap=cap) for p in (0, 182)], 0)          # month-by-month shape at median parameters
    mo = np.array([(s * poa)[mon == k].sum(0) / np.maximum(poa[mon == k].sum(0), 1e-9) for k in range(12)]); mo *= c[1, :, -1] / np.maximum((s * poa).sum(0) / poa.sum(0), 1e-6)
    return np.moveaxis(c, 1, 2).reshape(21, -1), np.minimum(mo, .95), poa.sum(0) / 3 * PR, sup, X.T

if __name__ == "__main__":
    from features import climate
    os.makedirs(OUT, exist_ok=True); la, lo = np.meshgrid(LAT[LAT0:LAT1], LON, indexing="ij"); land = np.zeros(la.shape, bool)
    for a in (-.19, 0, .19):
        for b in (-.19, 0, .19): land |= globe.is_land(np.clip(la + a, -90, 90), (lo + b + 180) % 360 - 180)
    r, c = np.nonzero(land); print("cells", len(r), flush=True); la, lo = la[r, c], lo[r, c]; x = [v.astype("f4") for v in load(la, lo)]; X = climate(x[0], x[1], x[2], la, lo); print("loaded", flush=True)
    parts = np.array_split(np.arange(len(r)), 120); res = []
    with ProcessPoolExecutor(4) as p:
        for q in p.map(run, (tuple(v[..., k] for v in x) + (X[k], la[k], lo[k]) for k in parts)): res.append(q); len(res) % 10 or print(len(res), "of 120", flush=True)
    curve, m, y, sup, X = (np.concatenate([q[i] for q in res], -1) for i in range(5))
    np.savez_compressed(f"{OUT}/grid.npz", row=r, col=c, curve=curve.astype("f4"), month=m.astype("f4"), y=y.astype("f4"), support=sup.astype("f4"), X=X.astype("f4"))
    q = lambda v: np.clip(np.rint(np.sqrt(v) * 255), 0, 255).astype("u1")      # loss = (byte / 255) ** 2, finer steps at low loss
    b = np.concatenate([q(curve), q(m), np.clip(np.rint(y / 10), 0, 255).astype("u1")[None], np.rint(np.clip(sup, 0, 1) * 255).astype("u1")[None]])
    json.dump(dict(lat0=round(float(LAT[LAT0]), 1), step=.4, rows=land.shape[0], cols=900, n=len(r), intervals=dc.INTERVALS,
        land=base64.b64encode(np.packbits(land.ravel())).decode(), bytes=base64.b64encode(b.tobytes()).decode()), open(f"{OUT}/grid.json", "w"))
    print("json MB", os.path.getsize(f"{OUT}/grid.json") / 1e6)
