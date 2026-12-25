"""Does dust removal between rains, or US readings, improve the model on places it never saw?
usage: learn_removal.py FEATURES OUT.json FORM(none|const|wind|near) US(0|1) SHARD/OF.   near: no removal, plus an effect shared by neighbours that fades with distance.   A group of sites known only by its middle loss is one reading."""
import sys, json, warnings; warnings.filterwarnings("ignore"); import numpy as np
def km(a, b, c, d):
    a, b, c, d = map(np.radians, (a, b, c, d)); return 6371 * np.arccos(np.clip(np.sin(a)[:, None] * np.sin(c) + np.cos(a)[:, None] * np.cos(c) * np.cos(b[:, None] - d), -1, 1))
def data(path, form):
    f = np.load(path); Q = f["const" if form in ("none", "near") else form]; g, p = f["group"], f["place"]; key = [x or f"#{i}" for i, x in enumerate(g)]; u = list(dict.fromkeys(key))
    G = np.array([[k == x for k in key] for x in u], float); one = G.argmax(1); G /= G.sum(1, keepdims=True); X = G @ f["X"]; n43 = [not x.startswith("US") and not x.startswith("Cal") and p[i] != "Phoenix" for x, i in zip(u, one)]
    mu, sd = X[n43].mean(0), X[n43].std(0); size = (G > 0).sum(1); place = np.array([g[i] or p[i] for i in one])
    return dict(Q=Q, G=G, km=km(f["lat"], f["lon"], f["lat"], f["lon"]), lat=f["lat"], lon=f["lon"], Xrow=f["X"], X=X, Z=(X - mu) / sd, mu=mu, sd=sd, y=f["y"][one], q=f["q"][one], place=place, pid=np.unique(place, return_inverse=True)[1], size=size, us=~np.array(n43), shed=f["shed"])
def bayes(d, form, warm=300, draws=400, chains=1):
    import jax, jax.numpy as jnp, numpyro, numpyro.distributions as dist; from numpyro.infer import MCMC, NUTS; from jax.scipy.special import erf
    RAIN = np.array([.3, 1, 2, 5, 10, 20.])
    Q, Z, G, ly = jnp.array(d["Q"]), jnp.array(d["Z"]), jnp.array(d["G"]), jnp.log(d["y"]); grp = jnp.array(d["size"] > 1, float); shr = jnp.where(grp > 0, .3, 1.)      # a group average hides most site-to-site scatter, but its own reading error (0.35) stays
    same = jnp.array(d["pid"][:, None] == d["pid"][None], float) * shr[:, None] * shr[None]; hard = jnp.where(d["q"] == 2, 2., 1.) * shr; ld = jnp.array(d["Xrow"][:, 0]); SH = jnp.array(d["shed"]); g = jnp.log(RAIN)
    D2 = lambda ell: (((Z[:, None] - Z[None]) / ell) ** 2).sum(-1)
    def physics(lf, cap, lr, k):
        i = jnp.clip(jnp.searchsorted(g, lr) - 1, 0, len(g) - 2); u = jnp.clip((lr - g[i]) / (g[i + 1] - g[i]), 0, 1); j = jnp.clip(jnp.searchsorted(SH, k) - 1, 0, len(SH) - 2); v = jnp.clip((k - SH[j]) / (SH[j + 1] - SH[j]), 0, 1)
        m = jax.lax.dynamic_slice(Q, (0, j, i, 0), (Q.shape[0], 2, 2, Q.shape[3])) * jnp.exp(lf)[:, None, None, None]; L = (cap * erf(.17 * jnp.maximum(m, 1e-7) ** .8473 * .3437 / cap)).mean(-1)
        return jnp.log((1 - v) * ((1 - u) * L[:, 0, 0] + u * L[:, 0, 1]) + v * ((1 - u) * L[:, 1, 0] + u * L[:, 1, 1]))
    def model(seen):
        tau, s = numpyro.sample("tau", dist.HalfNormal(.7)), numpyro.sample("s", dist.HalfNormal(.5)); a, b = numpyro.sample("a", dist.Normal(1., 1.)), numpyro.sample("b", dist.Normal(-.5, .5))
        cap = jnp.minimum(.3437 + numpyro.sample("cap_extra", dist.HalfNormal(.25)), .95); lr = numpyro.sample("lr", dist.Normal(.7, .8)); k = numpyro.sample("shed", dist.HalfNormal(.05)) if form in ("const", "wind") else 0.
        gs = numpyro.sample("g", dist.HalfNormal(.7)); ell = numpyro.sample("ell", dist.LogNormal(.7, .5).expand([5])); KG = gs ** 2 * jnp.exp(-D2(ell) / 2)
        if form == "near": h, far = numpyro.sample("h", dist.HalfNormal(.7)), numpyro.sample("far", dist.LogNormal(np.log(1000.), .7)); KG = KG + h ** 2 * G @ jnp.exp(-jnp.array(d["km"]) / far) @ G.T
        mu = numpyro.deterministic("mu", G @ physics(a + b * ld, cap, lr, k)); C = tau ** 2 * same + jnp.diag((s * hard) ** 2 + 1e-4 + .35 ** 2 * grp) + KG + jnp.diag(1e6 * (1 - seen)); r = jnp.where(seen > 0, ly - mu, 0.)
        numpyro.deterministic("mu2", mu + KG @ jnp.linalg.solve(C, r)); numpyro.deterministic("v2", jnp.diag(KG - KG @ jnp.linalg.solve(C, KG)) + tau ** 2 * shr ** 2 + (s * hard) ** 2 + .35 ** 2 * grp)
        numpyro.sample("y", dist.MultivariateNormal(mu, C), obs=jnp.where(seen > 0, ly, mu))
    mc = MCMC(NUTS(model, target_accept_prob=.9), num_warmup=warm, num_samples=draws, num_chains=chains, chain_method="vectorized", progress_bar=False, jit_model_args=True)
    def fit(seen, seed=0): mc.run(jax.random.PRNGKey(seed), jnp.array(seen, "f4")); return {k: np.array(v) for k, v in mc.get_samples().items()}, mc
    return fit
if __name__ == "__main__":
    path, out, form, us, sh = sys.argv[1:6]; i, of = map(int, sh.split("/")); d = data(path, form); fit = bayes(d, form); ly = np.log(d["y"]); base = np.ones(len(ly)) if us == "1" else 1. - d["us"]; res = []
    P = list(dict.fromkeys(d["place"])); folds = [[p] for p in P if us == "1" or not d["us"][d["place"] == p][0]] + ([] if us == "1" else [[p for p in P if d["us"][d["place"] == p][0]]])
    for F in folds[i::of]:
        k = np.isin(d["place"], F); s, _ = fit(base * ~k); m, v = s["mu2"][:, k], s["v2"][:, k]
        for n, r in enumerate(np.flatnonzero(k)): res.append(dict(place=str(d["place"][r]), us=bool(d["us"][r]), y=float(d["y"][r]), pred=float(np.exp(np.median(m[:, n]))), lp=float(np.log(np.mean(np.exp(-(ly[r] - m[:, n]) ** 2 / 2 / v[:, n]) / np.sqrt(2 * np.pi * v[:, n])))), shed=float(np.median(s["shed"])) if "shed" in s else 0.))
    json.dump(res, open(out, "w"))
