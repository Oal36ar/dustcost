"""Local correction: how wrong the global model was at nearby measured places, fading with distance.   usage: local_correction.py build/rm/none_0 FEATURES
Inputs are held-out errors of the unchanged global model at every place, so nothing here has seen its own answer. Three numbers are learned by maximum likelihood (with weak priors), again inside every fold:
h: size of the shared effect, t: scatter that is not shared, far: distance over which it fades."""
import sys, json, glob, numpy as np; from scipy.optimize import minimize; from learn_removal import data, km
def load(prefix, feats):
    d = data(feats, "none"); r = [x for p in sorted(glob.glob(prefix + "_*.json")) for x in json.load(open(p))]; P = list(dict.fromkeys(x["place"] for x in r)); e = np.array([np.mean([np.log(x["y"] / x["pred"]) for x in r if x["place"] == p]) for p in P])
    A = np.array([(d["G"][d["place"] == p]).mean(0) for p in P]); return P, e, A, d, r
def kernel(A, dist, B, far): return A @ np.exp(-dist / far) @ B.T
def nll(q, e, A, D):
    h, t, far = np.exp(q); C = h ** 2 * kernel(A, D, A, far) + t ** 2 * np.eye(len(e)); L = np.linalg.cholesky(C); z = np.linalg.solve(L, e)
    return z @ z / 2 + np.log(np.diag(L)).sum() + ((q[2] - np.log(1000)) / .7) ** 2 / 2 + (h / .7) ** 2 / 2 - q[0] + (t / .7) ** 2 / 2 - q[1]
def fit(e, A, D): return np.exp(min((minimize(nll, np.log(x), (e, A, D), method="Nelder-Mead") for x in ((.5, .5, 1000), (.2, .7, 500), (.9, .3, 2000))), key=lambda o: o.fun).x)
def predict(q, e, A, D, B, DB): h, t, far = q; k = h ** 2 * kernel(B, DB, A, far); C = h ** 2 * kernel(A, D, A, far) + t ** 2 * np.eye(len(e)); return k @ np.linalg.solve(C, e), h ** 2 - np.einsum("ij,ji->i", k, np.linalg.solve(C, k.T))
if __name__ == "__main__":
    P, e, A, d, r = load(*sys.argv[1:3]); D = d["km"]; us = np.array([p in ("US stations", "California sites", "Phoenix") for p in P]); c = np.zeros(len(P))
    for i in range(len(P)): k = np.arange(len(P)) != i; q = fit(e[k], A[k], D); c[i] = predict(q, e[k], A[k], D, A[i:i + 1], D)[0][0]
    c0 = np.zeros(len(P))
    for i in np.flatnonzero(~us): k = (np.arange(len(P)) != i) & ~us; c0[i] = predict(fit(e[k], A[k], D), e[k], A[k], D, A[i:i + 1], D)[0][0]
    corr = dict(zip(P, c)); corr0 = dict(zip(P, c0)); pl = np.array([x["place"] for x in r]); w = 1 / np.array([(pl == p).sum() for p in pl]); ee = np.log([x["pred"] / x["y"] for x in r]); u = np.array([x["us"] for x in r])
    S = lambda z, k: f"error x{np.exp(np.sqrt(np.average(z[k] ** 2, weights=w[k]))):.2f}, bias x{np.exp(np.average(z[k], weights=w[k])):.2f}, within 2x {np.average(abs(z[k]) < np.log(2), weights=w[k]):.0%}"
    for n, cc in (("global model only", dict.fromkeys(P, 0)), ("local, US readings out", corr0), ("local, US readings in", corr)): z = ee + np.array([cc[p] for p in pl]); print(f"{n:24s} 29 places: {S(z, ~u)}" + ("" if n.endswith("out") else "   3 US readings: " + S(z, u) + " " + ", ".join(f"{pl[i]} {np.exp(z[i]) * r[i]['y']:.1%} vs {r[i]['y']:.1%}" for i in np.flatnonzero(u))))
    q = fit(e, A, D); print("fitted on everything: h, t, km =", q.round(3)); print("largest changes outside the US:", sorted(((round(float(np.exp(corr[p])), 2), p) for p in np.array(P)[~us]), key=lambda x: -abs(np.log(x[0])))[:8])
