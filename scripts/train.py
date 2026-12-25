"""Final fit on all field data, convergence checks, export to dustcost/weights.npz.  usage: train.py build/features.npz"""
import sys, os, json, numpy as np; sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..")]
import learn; from numpyro.diagnostics import summary
d = learn.data(sys.argv[1]); fit = learn.bayes("hybrid_gp", d, 600, 500, 4); m, v, s, mc = fit(np.ones(len(d["y"])), 1)
keys = ("a", "b", "cap_extra", "lr", "tau", "s", "g", "ell"); S = summary({k: x for k, x in mc.get_samples(group_by_chain=True).items() if k in keys}); rh = max(float(np.max(x["r_hat"])) for x in S.values()); ne = min(float(np.min(x["n_eff"])) for x in S.values())
print(f"worst r-hat {rh:.3f}, smallest effective sample {ne:.0f}, divergences {int(mc.get_extra_fields()['diverging'].sum())} of {len(s['a'])}")
q = lambda x: "  ".join(f"{y:.2f}" for y in np.quantile(x, [.1, .5, .9]))
print("dust exponent (1+b)", q(1 + s["b"])); print("most light dust can block", q(np.minimum(.3437 + s["cap_extra"], .95))); print("rain that washes, mm/day", q(np.exp(s["lr"]))); print("site-to-site spread tau", q(s["tau"])); print("noise s", q(s["s"])); print("GP size g", q(s["g"]))
for i, f in enumerate(("log_dust", "humidity", "wind", "fine_share", "rain_days")): print(f"  length scale {f:10s}", q(s["ell"][:, i]))
k = np.linspace(0, len(s["a"]) - 1, 120).astype(int); Z, hard = d["Z"], np.where(d["q"] == 2, 2., 1.); same = d["pid"][:, None] == d["pid"][None]; A, I = [], []; ly = np.log(d["y"])
for j in k:
    KG = s["g"][j] ** 2 * np.exp(-(((Z[:, None] - Z[None]) / s["ell"][j]) ** 2).sum(-1) / 2); iC = np.linalg.inv(KG + s["tau"][j] ** 2 * same + np.diag((s["s"][j] * hard) ** 2 + 1e-4)); I.append(iC); A.append(iC @ (ly - s["mu"][j]))
np.savez_compressed("dustcost/weights.npz", **{n: s[n][k].astype("f8") for n in ("a", "b", "lr", "tau", "s", "g", "ell")}, cap=np.minimum(.3437 + s["cap_extra"][k], .95), alpha=np.array(A), iC=np.array(I).astype("f4"), Z=Z, mu=d["mu"], sd=d["sd"])
from dustcost import learned; lm, lv, sup = learned.posterior(d["X"], d["Q"][:, None]); print("numpy matches JAX: largest gap in log loss", float(abs(lm[:, :, 0] - s["mu2"][k]).max()), " size KB", os.path.getsize("dustcost/weights.npz") // 1024)
base = np.median(d["X"], 0); g = []
for h in (.25, .35, .45, .55, .65): x = base.copy(); x[1] = h; g.append(x)
fake = np.repeat(d["Q"][:1, None], 5, 0); e = learned.posterior(np.array(g), fake)[0][:, :, 0]; print("loss relative to 45% humidity at 25,35,45,55,65%:", np.exp(np.median(e - e[:, 2:3], 0)).round(2))
