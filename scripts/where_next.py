"""Active learning: which measurements would shrink the map's uncertainty most?  usage: where_next.py build/grid.npz site/cities.json OUT.json
Greedy choice of cities by total Gaussian-process variance removed over all land between 45S and 45N, weighted by area."""
import sys, os, json, numpy as np; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); from dustcost import learned
g = np.load(sys.argv[1]); W = learned.weights(); C = json.load(open(sys.argv[2])); lat, lon = -90 + .4 * (g["row"] + 85), -180 + .4 * g["col"]; key = {(r, c): i for i, (r, c) in enumerate(zip(g["row"], g["col"]))}
cand = [(c[0], c[1], key[k]) for c in C[:1500] if abs(c[2]) < 45 and (k := (round((c[2] + 90) / .4) - 85, round((c[3] + 180) / .4) % 900)) in key]
T = np.flatnonzero(abs(lat) < 45)[::9]; w = np.cos(np.radians(lat[T])); w /= w.sum(); Z = ((g["X"].T if g["X"].shape[0] == 5 else g["X"]) - W["mu"]) / W["sd"]; ZT, ZC = Z[T], Z[[c[2] for c in cand]]
draws = np.linspace(0, len(W["a"]) - 1, 12).astype(int); k = lambda A, B, d: W["g"][d] ** 2 * np.exp(-(((A[:, None] - B[None]) / W["ell"][d]) ** 2).sum(-1) / 2)
S = []
for d in draws:
    a, b, iC = k(ZT, W["Z"], d), k(ZC, W["Z"], d), W["iC"][d]; S.append([k(ZT, ZC, d) - a @ iC @ b.T, k(ZC, ZC, d) - b @ iC @ b.T, np.full(len(T), W["g"][d] ** 2) - ((a @ iC) * a).sum(1), W["s"][d] ** 2 + W["tau"][d] ** 2])
start = np.mean([w @ s[2] for s in S]); out = []
for _ in range(8):
    gain = np.mean([w @ (s[0] ** 2) / (np.diag(s[1]) + s[3]) for s in S], 0); j = int(gain.argmax())
    for s in S:
        den = s[1][j, j] + s[3]; c, q = s[0][:, j].copy(), s[1][:, j].copy(); s[2] -= c ** 2 / den; s[0] -= np.outer(c, q) / den; s[1] -= np.outer(q, q) / den
    left = np.mean([w @ s[2] for s in S]) / start; out.append([cand[j][0], cand[j][1], round(float(lat[cand[j][2]]), 2), round(float(lon[cand[j][2]]), 2), round(float(1 - left), 3)]); print(out[-1], flush=True)
json.dump(out, open(sys.argv[3], "w"))
