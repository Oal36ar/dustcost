"""Figure for docs/1-yield-drivers.md: what each driver costs in Dubai, and how predictions compare with real rooftops."""
import sys; sys.path.insert(0, ".")
import pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from dustcost import chain, weather
BROWN, BLUE, INK, GREY = "#9a5b1f", "#2563a8", "#2b2620", "#8a8378"
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": GREY})
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.6), width_ratios=[1.25, 1]); s = chain.System(25.2, 55.3)
f = [x for x in chain.waterfall(chain.run(weather.hourly(25.2, 55.3), s, .083), s) if x[0] not in ("ageing", "clipping")]
for i, (n, c, left) in enumerate(f):
    a.barh(i, left if i == 0 else abs(c), left=0 if i == 0 else min(left, left - c), height=.62, color=GREY if i == 0 else BROWN, alpha=1 if n in ("sunlight", "dust") else .5)
    a.text(max(left, left - c if i else left) + 25, i, f"{left:,.0f}" if i == 0 else f"{c / (left - c):+.0%}", va="center")
a.barh(len(f), f[-1][2], height=.62, color=GREY); a.text(f[-1][2] + 25, len(f), f"{f[-1][2]:,.0f}", va="center")
a.set_yticks(range(len(f) + 1), [chain.LABELS[n] for n, *_ in f] + ["Electricity delivered"]); a.invert_yaxis(); a.set_xlim(0, 2450); a.set_xlabel("kWh per installed kW, per year")
a.set_title("Dubai, tilt 25°, cleaned monthly (model)", loc="left", fontsize=11, weight="bold")
e = pd.read_csv("data/chain_rooftops.csv")["error"] * 100; far = (e.abs() > 50).sum()
b.axvspan(-10, 10, color="#efe9df", zorder=0); b.hist(e, bins=range(-50, 55, 5), color=BLUE, edgecolor="white", linewidth=1.5); b.axvline(e.median(), color=INK, lw=1.5)
top = b.get_ylim()[1]; b.set_ylim(0, top * 1.16); b.text(e.median() + 2, top * 1.07, f"middle {e.median():+.1f}%".replace("-", "−")); b.set_xlabel("Prediction compared with the meter, %"); b.set_ylabel("Rooftops")
b.set_title(f"{len(e)} US rooftops the code had never seen", loc="left", fontsize=11, weight="bold"); b.text(-50, top * 1.07, "shaded: within 10%", color=INK, fontsize=9)
if far: b.text(1, -.2, f"{far} beyond ±50% not drawn", transform=b.transAxes, ha="right", fontsize=8.5)
for x in (a, b): x.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("docs/yield-drivers.png", dpi=160)
