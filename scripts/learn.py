"""Benchmark: physics-only, pure machine learning and physics-informed learning, all predicting places they never saw.
usage: learn.py build/features.npz build/bench_NAME.json MODEL [place|region]"""
import sys, json, time, os, numpy as np
RAIN = np.array([0.3, 1, 2, 5, 10, 20.0]); K = 24
REGION = dict(gulf="Doha,Al Ain,Muscat,Kuwait,Rumah", iran_s_asia="Tehran,Lahore,Taxila,Gandhinagar,Mumbai", n_africa_levant="Ben Guerir,Laghouat,Cairo,Aswan,Khartoum,Beirut,Nicosia,Malaga",
              w_africa="Senegal,Niamey", southern="Nairobi,Pretoria,Kalkbult,Alice Springs", americas="Aguascalientes,Belo Horizonte,Santiago,Arica coast,Calama")

def data(path):
    d = dict(np.load(path)); n = len(d["y"]); Q = np.zeros((n, len(RAIN), K), "f4")      # squeeze every exposure to K weighted quantiles of piled-up dust
    for i in range(n):
        w = d["W"][i].ravel(); k = w > 0
        for t in range(len(RAIN)):
            m = d["M"][i, :, :, t].ravel()[k]; o = m.argsort(); c = np.cumsum(w[k][o]); Q[i, t] = m[o][np.minimum(np.searchsorted(c, (np.arange(K) + .5) / K * c[-1]), len(o) - 1)]
    d["Q"] = Q; mu, sd = d["X"].mean(0), d["X"].std(0); d["Z"] = (d["X"] - mu) / sd; d["mu"], d["sd"] = mu, sd; del d["M"], d["W"]
    p = d["place"]; d["pid"] = np.unique(p, return_inverse=True)[1]; reg = {q: r for r, s in REGION.items() for q in s.split(",")}; d["region"] = np.array([reg[q] for q in p]); return d

# ---------- physics-informed models (JAX: gradients flow through the dust physics) ----------
def bayes(kind, d, warm=500, draws=500, chains=2):
    import jax, jax.numpy as jnp, numpyro, numpyro.distributions as dist; from numpyro.infer import MCMC, NUTS
    from jax.scipy.special import erf
    Q, Z, ly = jnp.array(d["Q"]), jnp.array(d["Z"]), jnp.log(d["y"]); same = jnp.array(d["pid"][:, None] == d["pid"][None], "f4"); hard = jnp.where(d["q"] == 2, 2.0, 1.0); ld = jnp.array(d["X"][:, 0])
    def physics(lf, cap, lr):      # lf: log dust factor per row; cap: most light dust can block; lr: log rain (mm) that washes
        g = jnp.log(RAIN); i = jnp.clip(jnp.searchsorted(g, lr) - 1, 0, len(g) - 2); u = jnp.clip((lr - g[i]) / (g[i + 1] - g[i]), 0, 1)
        m = jax.lax.dynamic_slice_in_dim(Q, i, 2, 1) * jnp.exp(lf)[:, None, None]; L = (cap * erf(0.17 * jnp.maximum(m, 1e-7) ** 0.8473 * 0.3437 / cap)).mean(-1); return jnp.log((1 - u) * L[:, 0] + u * L[:, 1])
    def model(seen):
        tau, s = numpyro.sample("tau", dist.HalfNormal(0.7)), numpyro.sample("s", dist.HalfNormal(0.5)); a = numpyro.sample("a", dist.Normal(1.0, 1.0)); cov = tau ** 2 * same + jnp.diag((s * hard) ** 2 + 1e-4)
        if kind == "raw": lf = 0 * ld + 0 * a
        elif kind == "one_rate": lf = a - ld
        else: lf = a + numpyro.sample("b", dist.Normal(-0.5, 0.5)) * ld
        cap, lr = 0.3437, 0.0
        if kind in ("hybrid", "hybrid_nn", "hybrid_gp"):
            cap = 0.3437 + numpyro.sample("cap_extra", dist.HalfNormal(0.25)); cap = jnp.minimum(cap, 0.95); lr = numpyro.sample("lr", dist.Normal(0.7, 0.8))
        if kind == "hybrid": g = numpyro.sample("g", dist.HalfNormal(0.5)); lf = lf + Z[:, 1:] @ (g * numpyro.sample("w", dist.Normal(0, 1).expand([4])))
        if kind == "hybrid_nn":    # a small Bayesian neural net sits inside the physics and learns what the equations miss
            g = numpyro.sample("g", dist.HalfNormal(0.7)); W1 = numpyro.sample("W1", dist.Normal(0, 1).expand([5, 8])); b1 = numpyro.sample("b1", dist.Normal(0, 1).expand([8])); W2 = numpyro.sample("W2", dist.Normal(0, 1).expand([8]))
            lf = lf + g * jnp.tanh(Z @ W1 / 5 ** .5 + b1) @ W2 / 8 ** .5
        if kind == "hybrid_gp":    # Gaussian process over climate
            g = numpyro.sample("g", dist.HalfNormal(0.7)); ell = numpyro.sample("ell", dist.LogNormal(0.7, 0.5).expand([5])); D2 = (((Z[:, None] - Z[None]) / ell) ** 2).sum(-1); KG = g ** 2 * jnp.exp(-D2 / 2)
        mu = numpyro.deterministic("mu", physics(lf, cap, lr))
        if kind == "hybrid_gp":    # linearised: the GP moves log-loss directly
            C = cov + KG + jnp.diag(1e6 * (1 - seen)); r = jnp.where(seen > 0, ly - mu, 0.0); numpyro.deterministic("mu2", mu + KG @ jnp.linalg.solve(C, r)); numpyro.deterministic("v2", jnp.diag(KG - KG @ jnp.linalg.solve(C, KG)))
        else: C = cov + jnp.diag(1e6 * (1 - seen))
        numpyro.sample("y", dist.MultivariateNormal(mu, C), obs=jnp.where(seen > 0, ly, mu))
    mc = MCMC(NUTS(model, target_accept_prob=0.9), num_warmup=warm, num_samples=draws, num_chains=chains, chain_method="vectorized", progress_bar=False, jit_model_args=True)
    def fit(seen, seed=0):
        mc.run(jax.random.PRNGKey(seed), jnp.array(seen, "f4")); s = {k: np.array(v) for k, v in mc.get_samples().items()}; m = s.get("mu2", s["mu"]); v = s["tau"][:, None] ** 2 + (s["s"][:, None] * np.array(hard)) ** 2 + s.get("v2", 0); return m, v, s, mc
    return fit

# ---------- pure machine learning: same inputs, no equations ----------
def pure(kind, d):
    from sklearn.pipeline import make_pipeline as P; from sklearn.preprocessing import StandardScaler as S
    X = np.column_stack([d["X"], np.log(d["days"]), d["kind"] == 0, d["kind"] == 1]).astype(float); ly = np.log(d["y"])
    def fit(seen, seed=0):
        from sklearn.linear_model import BayesianRidge; from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor; from sklearn.gaussian_process import GaussianProcessRegressor as G, kernels as k; from sklearn.neural_network import MLPRegressor
        i = np.flatnonzero(seen); w = 1 / np.bincount(d["pid"])[d["pid"][i]]; w = w * np.where(d["q"][i] == 2, .5, 1); A, b = X[i], ly[i]
        if kind == "mean": m = np.full(len(X), np.average(b, weights=w))
        elif kind == "ridge": m = P(S(), BayesianRidge()).fit(A, b).predict(X)
        elif kind == "forest": m = RandomForestRegressor(400, min_samples_leaf=2, random_state=seed, n_jobs=1).fit(A, b, w).predict(X)
        elif kind == "boosting": m = GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=.05, subsample=.7, random_state=seed).fit(A, b, w).predict(X)
        elif kind == "gp": m = P(S(), G(k.ConstantKernel() * k.RBF(np.ones(X.shape[1])) + k.WhiteKernel(), normalize_y=True, n_restarts_optimizer=2, random_state=seed)).fit(A, b).predict(X)
        elif kind == "neural_net":
            mu, sd = b.mean(), b.std(); m = np.mean([P(S(), MLPRegressor(hidden_layer_sizes=(32, 32), alpha=1.0, solver="lbfgs", max_iter=1000, random_state=e)).fit(A, (b - mu) / sd).predict(X) for e in range(20)], 0) * sd + mu
        return m[None], None, None, None
    return fit

if __name__ == "__main__":
    import warnings; warnings.filterwarnings("ignore"); f, out, kind = sys.argv[1:4]; by = sys.argv[4] if len(sys.argv) > 4 else "place"; d = data(f); g = d[by]; ly = np.log(d["y"]); t = time.time(); PURE = ("mean", "ridge", "forest", "boosting", "gp", "neural_net")
    fit = pure(kind, d) if kind in PURE else bayes(kind, d, 300, 400, 1); med, lo, hi, lp = (np.full(len(ly), np.nan) for _ in range(4)); rng = np.random.default_rng(0)
    for u in np.unique(g):
        k = g == u; m, v, _, _ = fit((~k).astype(float)); med[k] = np.median(m[:, k], 0)
        if v is not None:
            z = m[:, k] + rng.normal(size=m[:, k].shape) * np.sqrt(v[:, k]); lo[k], hi[k] = np.quantile(z, [.1, .9], axis=0); lp[k] = np.log(np.mean(np.exp(-(ly[k] - m[:, k]) ** 2 / 2 / v[:, k]) / np.sqrt(2 * np.pi * v[:, k]), 0))
    w = 1 / np.bincount(d["pid"])[d["pid"]]; e = med - ly; r = np.exp(np.sqrt(np.average(e ** 2, weights=w))); W2 = np.average(abs(e) < np.log(2), weights=w); cov = np.average((ly >= lo) & (ly <= hi), weights=w) if np.isfinite(lo).all() else None
    json.dump(dict(model=kind, by=by, typical_error=r, bias=float(np.exp(np.average(e, weights=w))), within2=W2, cover80=cov, logscore=float(np.average(lp, weights=w)) if cov is not None else None, pred=np.exp(med).tolist(), lo=np.exp(lo).tolist(), hi=np.exp(hi).tolist(), obs=d["y"].tolist(), place=d["place"].tolist()), open(out, "w"))
    print(f"{by:6s} {kind:11s} error x{r:.2f}  bias x{np.exp(np.average(e, weights=w)):.2f}  within 2x {W2:.0%}  80% range holds {'-' if cov is None else format(cov, '.0%')}  {time.time() - t:.0f}s", flush=True)
