"""Scores own_data_dry_roofs.py.  usage: own_data_dry_score.py 'build/own/dry_even_*.json'"""
import sys, glob, json, numpy as np
R = [x for p in sorted(glob.glob(sys.argv[1])) for x in json.load(open(p))]; rng = np.random.default_rng(0)
for lo, hi in ((21, 999), (21, 60), (60, 999)):
    S = [x for x in R if lo <= x["dry"] < hi]; ids = sorted({x["roof"] for x in S}); G = {i: np.array([[x["real"], x["fit"], x["prior"]] for x in S if x["roof"] == i]) for i in ids}; A = np.concatenate(list(G.values()))
    B = np.array([np.concatenate([G[i] for i in rng.choice(ids, len(ids))]).mean(0) for _ in range(1000)]); c = lambda a: np.corrcoef(a[:, 0], a[:, 1])[0, 1]
    print(f"dry {lo}-{hi} days: {len(S)} rains, {len(ids)} roofs | measured {A[:, 0].mean():+.1%} ({np.quantile(B[:, 0], .05):+.1%} to {np.quantile(B[:, 0], .95):+.1%}), middle {np.median(A[:, 0]):+.1%} | fitted {A[:, 1].mean():+.1%} | global only {A[:, 2].mean():+.1%} | correlation fitted {c(A):.2f}, global {np.corrcoef(A[:, 0], A[:, 2])[0, 1]:.2f}")
