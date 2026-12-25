"""Table of held-out scores from learn_removal.py shards.  usage: compare_removal.py build/rm"""
import json, glob, sys, numpy as np
B = {}
for u in "01":
    for f in ("none", "const", "wind", "near"):
        r = [x for p in sorted(glob.glob(f"{sys.argv[1]}/{f}_{u}_*.json")) for x in json.load(open(p))]; pl = np.array([x["place"] for x in r]); w = 1 / np.array([(pl == p).sum() for p in pl]); e = np.log([x["pred"] / x["y"] for x in r]); us = np.array([x["us"] for x in r]); lp = np.array([x["lp"] for x in r]); k = ~us
        B[f, u] = {p: np.mean(lp[pl == p]) for p in pl}
        print(f"{f:5s} US readings {'in' if u == '1' else 'out'} | 29 places: error x{np.exp(np.sqrt(np.average(e[k] ** 2, weights=w[k]))):.2f} bias x{np.exp(np.average(e[k], weights=w[k])):.2f} within 2x {np.average(abs(e[k]) < np.log(2), weights=w[k]):.0%} logscore {np.average(lp[k], weights=w[k]):.3f} | " + ", ".join(f"{x['place']}: {x['pred']:.1%} vs {x['y']:.1%}" for x in r if x["us"]) + f" | logscore all {np.average(lp, weights=w):.3f} | shed/day {np.median([x['shed'] for x in r]):.2%}")
for u in "01":
    for f in ("const", "wind", "near"): d = np.array([B[f, u][p] - B["none", u][p] for p in B[f, u]]); print(f"{f} minus none, US {u}: {d.mean():+.3f} +/- {d.std() / len(d) ** .5:.3f}")
