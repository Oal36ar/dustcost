"""Where the US correction comes from.  usage: us_correction.py FEATURES (removal_features.py output for data/training_us.csv)
The global model never saw a US reading. Each US source is also predicted from the other two."""
import sys, os, numpy as np; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); import learn_removal as lr; from dustcost import learned
d = lr.data(sys.argv[1], "none"); p = d["G"] @ np.median(learned.posterior(d["Xrow"], d["Q"][:, 0][:, None])[0][:, :, 0], 0); u = np.flatnonzero(d["us"]); y = np.log(d["y"][u]); r = y - p[u]
for j, i in enumerate(u): print(f"{d['place'][i]:17s} global model {np.exp(p[i]):.1%}, measured {np.exp(y[j]):.2%}, ratio {np.exp(r[j]):.2f}; predicted from the other two {np.exp(p[i] + np.delete(r, j).mean()):.2%}")
print(f"factor {np.exp(r.mean()):.3f}, shipped {learned.US_FACTOR:.3f}"); s = r.copy(); s[0] = np.log(.0095) - p[u[0]]; t = r.copy(); t[0] = np.log(.0195) - p[u[0]]; print(f"if the stations' noon bias is 0 or a full point: {np.exp(s.mean()):.3f} to {np.exp(t.mean()):.3f}")
