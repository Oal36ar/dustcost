"""Benchmarks, held-out predictions, learned humidity effect and next measurements, for the page.  usage: build_evidence.py build site/evidence.json"""
import sys, os, json, csv, numpy as np; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); from dustcost import learned
B, out = sys.argv[1:3]; W = learned.weights(); J = lambda by, m: json.load(open(f"{B}/bench_{by}_{m}.json")); R = list(csv.DictReader(open("data/training.csv"))); f = np.load(f"{B}/features.npz")
N = [("hybrid_gp", "Physics + Gaussian process (this map)"), ("neural_net", "Neural network, 20 averaged"), ("boosting", "Gradient boosting"), ("hybrid_nn", "Physics + small neural network"), ("gp", "Gaussian process alone"), ("hybrid", "Physics + linear climate terms"), ("forest", "Random forest"), ("ridge", "Linear regression"), ("old", "Physics, one dust correction (v0.1)"), ("one_rate", "Same dust rate everywhere"), ("mean", "Always guess the average"), ("raw", "Published physics, no learning")]
bench = [[t, round(J("place", m)["typical_error"], 2), round(J("region", m)["typical_error"], 2)] for m, t in N]; h = J("place", "hybrid_gp")
sites = [dict(place=r["place"], lat=float(r["lat"]), lon=float(r["lon"]), days=int(r["days"]), kind=r["kind"], obs=round(float(r["loss_pct"]), 1), pred=round(h["pred"][i] * 100, 1), lo=round(h["lo"][i] * 100, 1), hi=round(min(h["hi"][i], 1) * 100, 1), src=r["source"].split(" ")[0].rstrip(";")) for i, r in enumerate(R)]
base = np.median(f["X"], 0); H = np.linspace(.25, .7, 16); X = np.repeat(base[None], 17, 0); X[:16, 1] = H; X[16, 1] = .45; Z = (X - W["mu"]) / W["sd"]
rng = np.random.default_rng(0); S = []
for d in range(len(W["a"])):          # full posterior, including the Gaussian process's own uncertainty
    k = lambda A, C: W["g"][d] ** 2 * np.exp(-(((A[:, None] - C[None]) / W["ell"][d]) ** 2).sum(-1) / 2); a = k(Z, W["Z"]); C = k(Z, Z) - a @ W["iC"][d] @ a.T; e = a @ W["alpha"][d] + rng.multivariate_normal(np.zeros(17), C + 1e-6 * np.eye(17), 20); S.append(e[:, :16] - e[:, 16:])
hum = [[round(float(x) * 100), *np.exp(q).round(3).tolist()] for x, q in zip(H, np.quantile(np.concatenate(S), [.1, .5, .9], 0).T)]
json.dump(dict(bench=bench, within2=h["within2"], cover80=h["cover80"], sites=sites, humidity=hum, next=json.load(open(f"{B}/next.json"))), open(out, "w")); print(h["within2"], h["cover80"], hum[0], hum[-1])
