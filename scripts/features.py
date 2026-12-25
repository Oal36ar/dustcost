"""Turn data/training.csv + 2023-2025 daily archives into learning inputs.  usage: features.py DATA_DIR OUT.npz
For each field measurement: dust piled up since the last wash on each sampled exposure (years x start dates), plus site climate."""
import sys, os, csv, json; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); D, OUT = sys.argv[1], sys.argv[2]
import numpy as np
sys.argv[1:] = [D, OUT]
from build_grid import load, near, mon
from dustcost.model import daily_dust
RAIN = np.array([0.3, 1, 2, 5, 10, 20.0])          # mm/day that washes the panel; the learner interpolates between these
FEATS = ["log_dust", "humidity", "wind", "fine_share", "rain_days"]

def climate(p25, p10, rain, la, lo):
    """Long-term site means, the same quantities the map uses. Humidity: Magnus formula from daily temperature and dew point."""
    t, d, w = (np.nan_to_num(near(v, la, lo)) for v in ("temp", "dew", "wind")); es = lambda x: np.exp(17.625 * x / (243.04 + x))
    dust = daily_dust(p25, p10, 0.0)              # flat-plane dust, so tilt is not mixed into the climate feature
    return np.stack([np.log(np.maximum(dust.mean(0), 1e-3) / .02), np.minimum(es(d) / es(t), 1).mean(0), w.mean(0), (p25.mean(0) / np.maximum(p10.mean(0), 1)), (rain >= 1).mean(0)], -1)

if __name__ == "__main__":
    R = list(csv.DictReader(open(os.path.join(os.path.dirname(__file__), "../data/training.csv")))); la, lo = (np.array([float(r[k]) for r in R]) for k in ("lat", "lon"))
    p25, p10, rain, poa, tilt = load(la, lo); X = climate(p25, p10, rain, la, lo)
    tilt = np.array([float(r["tilt"] or t) for r, t in zip(R, tilt)]); dust = daily_dust(p25, p10, tilt); S = 24
    M = np.zeros((len(R), S, 365, len(RAIN)), "f4"); W = np.zeros((len(R), S, 365), "f4")     # piled-up mass, averaging weights
    for i, r in enumerate(R):
        n = int(r["days"]); a, b = int(r["start_month"]) - 1, int(r["end_month"]) - 1; ok = (mon >= a) & (mon <= b) if a <= b else (mon >= a) | (mon <= b)
        s = np.flatnonzero(ok[:len(dust) - n + 1]); s = s[np.linspace(0, len(s) - 1, S).astype(int)]
        for j, s0 in enumerate(s):
            m = np.zeros(len(RAIN))
            for d in range(n):
                m = np.where((rain[s0 + d, i] >= RAIN) & (r["kind"] != "dry"), 0, m + dust[s0 + d, i]); M[i, j, d] = m
            W[i, j, :n] = poa[s0:s0 + n, i] if r["kind"] == "mean" else (np.arange(n) == n - 1); W[i, j] /= W[i, j].sum() * S
    np.savez_compressed(OUT, M=M, W=W, X=X, y=np.array([float(r["loss_pct"]) for r in R]) / 100, q=np.array([int(r["quality"]) for r in R]), days=np.array([int(r["days"]) for r in R]),
        kind=np.array([["dry", "end", "mean"].index(r["kind"]) for r in R]), place=np.array([r["place"] for r in R]), lat=la, lon=lo)
    for r, x in zip(R, X): print(f"{r['place']:16s} dust {np.exp(x[0])*.02:.3f} g/m2/d  RH {x[1]:.0%}  wind {x[2]:.1f}  fine {x[3]:.2f}  rainy days {x[4]:.0%}   {r['days']}d {r['kind']} {r['loss_pct']}%")
