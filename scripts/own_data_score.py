"""Scores of own_data_check.py shards.  usage: own_data_score.py 'build/own/dev_*.json'"""
import sys, glob, json, numpy as np
R = [x for p in sorted(glob.glob(sys.argv[1])) for x in json.load(open(p))]; print(len(R), "cases,", len({x["roof"] for x in R}), "roofs; middle true loss", f"{np.median([x['truth'] for x in R]):.1%}")
def line(n, S):
    if not S: return
    t = np.array([x["truth"] for x in S]); f = lambda k, S=S, t=t: (lambda e: f"typical miss {np.median(abs(e[:, 1] - t)) * 100:4.1f} pts, mean {np.mean(abs(e[:, 1] - t)) * 100:4.1f}, bias {np.mean(e[:, 1] - t) * 100:+5.1f}, range holds {np.mean((t >= e[:, 0]) & (t <= e[:, 2])):4.0%}, width {np.median(e[:, 2] - e[:, 0]) * 100:4.1f}")(np.array([x[k] for x in S]))
    print(f"{n:22s} n={len(S):3d}\n   own data    {f('est')}\n   global only {f('prior')}"); Q = [x for x in S if x["rd"]]
    if len(Q) > 4: print(f"   RdTools     {f('rd', Q, np.array([x['truth'] for x in Q]))} (gave an answer on {len(Q)} of {sum(x['tried'] for x in S)}); own data on the same cases: {f('est', Q, np.array([x['truth'] for x in Q]))}")
line("all", R)
for d in (90, 180, 365, 730): line(f"{d} days", [x for x in R if x["days"] == d])
line("washed by hand", [x for x in R if x["every"]]); line("never washed", [x for x in R if not x["every"]])
print("noise, drift medians", np.median([x["noise"] for x in R]).round(3), np.median([x["drift"] for x in R]).round(3))
