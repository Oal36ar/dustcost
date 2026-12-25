"""Every figure in the README and docs except yield-drivers.png, drawn from files in this repository. No downloads.   usage: figures.py [name ...]
Brown = the model, blue = a measurement, in every figure."""
import sys, json, base64; from pathlib import Path; R = Path(__file__).parents[1]; sys.path.insert(0, str(R))
import numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates; from matplotlib.colors import LinearSegmentedColormap
BROWN, BLUE, INK, MUTED, GRID, PAPER = "#9a5b1f", "#2563a8", "#2b2620", "#6b645a", "#e4dfd6", "#ffffff"
RAMP = LinearSegmentedColormap.from_list("dust", ["#f6eee2", "#e3c79f", "#c79257", "#9a5b1f", "#5e3410", "#331a06"])
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#b9b2a6", "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": PAPER, "axes.facecolor": PAPER})
res = lambda n: pd.read_csv(R / "data/results" / n)
def save(fig, name): fig.savefig(R / "docs" / f"{name}.png", dpi=160, bbox_inches="tight", pad_inches=.12); plt.close(fig); print(name)
def ring(ax, x, y, c, s=36, **k): return ax.scatter(x, y, s=s, color=c, edgecolor=PAPER, linewidth=1, **k)

def world():
    g = json.load(open(R / "site/grid.json")); land = np.unpackbits(np.frombuffer(base64.b64decode(g["land"]), "u1"))[:g["rows"] * g["cols"]].astype(bool); b = np.frombuffer(base64.b64decode(g["bytes"]), "u1").reshape(-1, g["n"]); m = np.full(land.shape, np.nan); m[land] = (b[13] / 255.) ** 2 * 100      # row 13: middle estimate, never cleaned
    fig, ax = plt.subplots(figsize=(11, 4.9)); im = ax.imshow(m.reshape(g["rows"], g["cols"]), origin="lower", extent=(-180.2, 179.8, g["lat0"] - .2, g["lat0"] - .2 + .4 * g["rows"]), cmap=RAMP, vmin=0, vmax=50, interpolation="nearest", aspect="auto")
    t = pd.read_csv(R / "data/training.csv").drop_duplicates("place"); ring(ax, t.lon, t.lat, BLUE, 30, zorder=3)
    ax.set(xlim=(-170, 180), ylim=(-56, 72), xticks=[], yticks=[]); ax.spines[:].set_visible(False); ax.set_title("Share of a year's solar energy lost to dust if panels are never washed (model, middle estimate)")
    c = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=.035, pad=.03, aspect=50, extend="max", ticks=range(0, 51, 10), format=lambda v, _: f"{v:.0f}%"); c.outline.set_visible(False)
    ax.scatter([-166], [-46], s=30, color=BLUE, edgecolor=PAPER); ax.text(-162, -46, f"the {len(t)} places with field\nreadings the model learned from", va="center", fontsize=9.5); save(fig, "world")

def readings():
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.9), width_ratios=[1, 1.15]); d = res("held_out_readings.csv"); inside = (d.measured >= d.low) & (d.measured <= d.high); lim = (.25, 100)
    a.plot(lim, lim, color=MUTED, lw=1.5, ls=(0, (4, 3)), zorder=1); a.vlines(d.measured, d.low, d.high, color=BROWN, alpha=.35, lw=1.6, zorder=2); a.scatter(d.measured, d.predicted, s=38, color=BROWN, edgecolor=PAPER, linewidth=1, zorder=3)
    a.set(xscale="log", yscale="log", xlim=lim, ylim=lim, xlabel="Loss measured in the field", ylabel="Loss predicted, place hidden from the model"); T = [.3, 1, 3, 10, 30, 100]
    for x in (a.xaxis, a.yaxis): x.set_major_locator(matplotlib.ticker.FixedLocator(T)); x.set_minor_locator(matplotlib.ticker.NullLocator()); x.set_major_formatter(lambda v, _: f"{v:g}%")
    a.set_title(f"{len(d)} field readings, {d.place.nunique()} places"); a.text(.03, .95, f"lines: 80% range\n{inside.sum()} of {len(d)} readings fall inside", transform=a.transAxes, va="top", fontsize=9.5); a.text(.33, .44, "exact match", rotation=41, fontsize=9, color=MUTED)
    N = dict(hybrid_gp="Physics + Gaussian process (used)", neural_net="Neural network, 20 averaged", boosting="Gradient boosting", hybrid_nn="Physics + small neural network", gp="Gaussian process alone", hybrid="Physics + linear climate terms", forest="Random forest", ridge="Linear regression", mean="Always guess the average", raw="Published physics, no learning")
    e = res("benchmark.csv"); e = e[(e.held_out == "place") & e.model.isin(N)].sort_values("typical_error"); y = np.arange(len(e)); b.barh(y, e.typical_error - 1, left=1, height=.55, color=[BROWN if m == "hybrid_gp" else "#cdbfa9" for m in e.model])
    for i, v in zip(y, e.typical_error): b.text(v + .08, i, f"×{v:.2f}", va="center")
    b.set_yticks(y, [N[m] for m in e.model], color=INK); b.invert_yaxis(); b.set(xlim=(1, 8.2), xlabel="Typical error on places never seen (×1 is perfect)"); b.xaxis.set_major_formatter(lambda v, _: f"×{v:g}"); b.tick_params(axis="y", length=0); b.spines["left"].set_visible(False); b.set_title("Same test for every method"); fig.tight_layout(w_pad=3); save(fig, "readings")

def plant():
    d = res("arbuckle_2018_2020.csv"); d["date"] = pd.to_datetime(d.date); d = d[(d.date >= "2018-03-01") & (d.date < "2019-02-01")]; fig, (a, b) = plt.subplots(2, 1, figsize=(11, 5.2), height_ratios=[4, 1], sharex=True)
    a.scatter(d.date, d.output_vs_clean * 100, s=16, color=BLUE, alpha=.3, linewidth=0, label="Measured, each day", zorder=2); a.plot(d.date, d.output_vs_clean.rolling(21, center=True, min_periods=8).median() * 100, color=BLUE, lw=2, label="Measured, 21-day middle", zorder=5); a.fill_between(d.date, 100 - d.dust_high * 100, 100 - d.dust_low * 100, color=BROWN, alpha=.18, lw=0, zorder=3, label="80% range of the fit"); a.plot(d.date, 100 - d.dust_mid * 100, color=BROWN, lw=2, zorder=4, label="Our fit: what dust leaves")
    a.set(ylim=(40, 130), ylabel="Output, % of a clean system"); a.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%"); a.grid(axis="y", color=GRID, lw=.8); a.set_axisbelow(True); a.legend(frameon=False, ncols=4, loc="lower left", bbox_to_anchor=(0, 1), fontsize=9.5, borderaxespad=.2); a.set_title("One dry summer at a 893 kW plant in California: output sags, then recovers with the rain", pad=28)
    b.bar(d.date, d.rain_mm, width=1, color=MUTED); b.set_ylabel("Rain, mm"); b.xaxis.set_major_locator(mdates.MonthLocator()); b.xaxis.set_major_formatter(mdates.DateFormatter("%b")); b.set_xlabel("March 2018 to January 2019"); b.set_xlim(d.date.min(), d.date.max()); fig.tight_layout(h_pad=.8); save(fig, "plant")

def own():
    d = res("own_data.csv"); fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.7), width_ratios=[1, 1.05]); lim = (.3, 60); a.plot(lim, lim, color=MUTED, lw=1.5, ls=(0, (4, 3))); a.vlines(d.true_loss, d.fit_low.clip(.3), d.fit_high, color=BROWN, alpha=.22, lw=1.4); a.scatter(d.true_loss, d.fit_mid, s=30, color=BROWN, edgecolor=PAPER, linewidth=.8, zorder=3)
    a.set(xscale="log", yscale="log", xlim=lim, ylim=lim, xlabel="Dust loss we put in", ylabel="Dust loss found"); T = [.5, 1, 3, 10, 30]
    for x in (a.xaxis, a.yaxis): x.set_major_locator(matplotlib.ticker.FixedLocator(T)); x.set_minor_locator(matplotlib.ticker.NullLocator()); x.set_major_formatter(lambda v, _: f"{v:g}%")
    a.set_title(f"{len(d)} cases with a known answer"); a.text(.03, .95, f"lines: 80% range\nheld the truth in {((d.true_loss >= d.fit_low) & (d.true_loss <= d.fit_high)).mean():.0%} of cases", transform=a.transAxes, va="top", fontsize=9.5)
    q = d[d.rdtools_mid.notna()]; miss = lambda k: (q[f"{k}_mid"] - q.true_loss).abs(); E = [("Fitted to the owner's data", miss("fit"), BROWN), ("Global map alone", miss("map"), "#cdbfa9"), ("RdTools", miss("rdtools"), "#cdbfa9")]
    for i, (n, e, c) in enumerate(E): lo, m, hi = e.quantile([.25, .5, .75]); b.hlines(i, lo, hi, color=c, lw=9, alpha=.55); b.scatter([m], [i], s=90, color=c, edgecolor=INK if c != BROWN else PAPER, linewidth=1, zorder=3); b.text(m, i - .2, f"{m:.1f}", ha="center", va="bottom")
    b.set_yticks(range(3), [x[0] for x in E], color=INK); b.set(ylim=(2.5, -.6), xlim=(0, None), xlabel="Miss, percentage points"); b.tick_params(axis="y", length=0); b.spines["left"].set_visible(False); b.set_title(f"Same {len(q)} cases, all three methods"); b.text(1, .02, "dot: middle case, bar: middle half of cases", transform=b.transAxes, ha="right", fontsize=9, color=MUTED); fig.tight_layout(w_pad=3); save(fig, "own-data")

def kwh():
    h = np.arange(5, 19.01, .02); sun = np.clip(np.sin(np.pi * (h - 6) / 12), 0, None) ** 1.25 * 40; use = np.full(len(h), 14.); dusty = sun * .85; fig, ax = plt.subplots(figsize=(8.6, 4.3))
    ax.fill_between(h, 0, np.minimum(dusty, use), color="#efe6d8", lw=0); ax.fill_between(h, use, np.maximum(dusty, use), color="#dfe7f0", lw=0); ax.fill_between(h, dusty, sun, color=BROWN, lw=0); ax.plot(h, sun, color=INK, lw=2); ax.axhline(14, color=MUTED, lw=1.5, ls=(0, (4, 3)))
    ax.text(12, 6, "used on site: saves the buying price", ha="center"); ax.text(12, 23, "sold to the grid:\nearns the selling price", ha="center"); ax.annotate("lost to dust:\nalmost all of it would have been sold", (14.6, 29), (15.5, 35), arrowprops=dict(arrowstyle="-", color=INK, lw=1), va="center"); ax.text(18.95, 14.7, "own use", ha="right", fontsize=9.5, color=MUTED)
    ax.set(xlim=(5, 19), ylim=(0, 43), ylabel="Power, kW"); ax.set_xticks(range(6, 19, 3), ["6:00", "9:00", "12:00", "15:00", "18:00"]); ax.set_title("Dust takes the top of the curve (drawn example, not data: 15% loss)"); fig.tight_layout(); save(fig, "lost-kwh")

if __name__ == "__main__":
    F = dict(world=world, readings=readings, plant=plant, own=own, kwh=kwh)
    for n in sys.argv[1:] or F: F[n]()
