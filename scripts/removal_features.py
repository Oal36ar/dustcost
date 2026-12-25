"""Learning inputs with dust REMOVAL between rains.  usage: removal_features.py DATA_DIR OUT.npz [training csv]
Adds one axis to features.py: each day the panel sheds a share k of its dust. Two forms: 'const' (same every day) and 'wind' (share grows with the day's wind above 2 m/s, scaled so an average day at the typical training place sheds k)."""
import sys, os, csv; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, ".."), H]; D, OUT = sys.argv[1:3]; CSV = sys.argv[3] if len(sys.argv) > 3 else os.path.join(H, "../data/training.csv")
import numpy as np
sys.argv[1:] = [D, OUT]
from build_grid import load, near, mon
from features import climate, RAIN
from dustcost.model import daily_dust
SHED = np.array([0, .005, .01, .02, .04, .08, .16]); K = 24; S = 24
if __name__ == "__main__":
    R = list(csv.DictReader(open(CSV))); la, lo = (np.array([float(r[k]) for r in R]) for k in ("lat", "lon")); p25, p10, rain, poa, tilt = load(la, lo); X = climate(p25, p10, rain, la, lo)
    tilt = np.array([float(r["tilt"] or t) for r, t in zip(R, tilt)]); dust = daily_dust(p25, p10, tilt); w = np.maximum(np.nan_to_num(near("wind", la, lo)) - 2, 0); w = w / np.median(w.mean(0)); Q = {}
    for form in ("const", "wind"):
        q = np.zeros((len(R), len(SHED), len(RAIN), K), "f4")
        for i, r in enumerate(R):
            n = int(r["days"]); a, b = int(r["start_month"]) - 1, int(r["end_month"]) - 1; ok = (mon >= a) & (mon <= b) if a <= b else (mon >= a) | (mon <= b)
            s = np.flatnonzero(ok[:len(dust) - n + 1]); s = s[np.linspace(0, len(s) - 1, S).astype(int)]; m = np.zeros((S, len(SHED), len(RAIN))); M = np.empty((n, *m.shape), "f4")
            for d in range(n):
                keep = np.exp(-SHED * (w[s + d, i][:, None] if form == "wind" else 1)); wet = (rain[s + d, i][:, None] >= RAIN) & (r["kind"] != "dry")
                m = np.where(wet[:, None], 0, m * keep.reshape(-1, len(SHED), 1) + dust[s + d, i][:, None, None]); M[d] = m
            W = poa[s[None] + np.arange(n)[:, None], i] if r["kind"] == "mean" else np.repeat((np.arange(n) == n - 1)[:, None] * 1., S, 1)
            W = W.ravel(); M = M.reshape(-1, len(SHED), len(RAIN)); keepr = W > 0; W = W[keepr]; M = M[keepr]; o = M.argsort(0); c = np.cumsum(W[o], 0); c /= c[-1:]; v = np.take_along_axis(M, o, 0)
            for k in range(K): q[i, :, :, k] = np.take_along_axis(v, np.minimum((c < (k + .5) / K).sum(0), len(v) - 1)[None], 0)[0]
        Q[form] = q
    np.savez_compressed(OUT, lat=la, lon=lo, const=Q["const"], wind=Q["wind"], shed=SHED, X=X, y=np.array([float(r["loss_pct"]) for r in R]) / 100, q=np.array([int(r["quality"]) for r in R]), place=np.array([r["place"] for r in R]), days=np.array([int(r["days"]) for r in R]), group=np.array([r.get("group") or "" for r in R]))
