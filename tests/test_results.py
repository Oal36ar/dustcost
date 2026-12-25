"""The headline numbers in the README and docs, recomputed from data/results, so the words cannot drift from the evidence."""
import re; from pathlib import Path
import numpy as np, pandas as pd, pytest
R = Path(__file__).parents[1]; res = lambda n: pd.read_csv(R / "data/results" / n); text = lambda p: (R / p).read_text()

def score(d, k):
    d = d[d[f"{k}_mid"].notna()]; assert ((d[f"{k}_low"] <= d[f"{k}_mid"]) & (d[f"{k}_mid"] <= d[f"{k}_high"])).all(), f"{k}: low, middle and high are out of order"
    return (d[f"{k}_mid"] - d.true_loss).abs().median(), ((d.true_loss >= d[f"{k}_low"]) & (d.true_loss <= d[f"{k}_high"])).mean()

@pytest.mark.parametrize("file, who, page, row", [
    ("own_data.csv", "fit", "docs/4-own-data.md", "| **Own data** | **{0:.1f} points** | **{1:.0%}** |"),
    ("own_data.csv", "map", "docs/4-own-data.md", "| Global model alone | {0:.1f} points | {1:.0%} |"),
    ("own_data.csv", "rdtools", "docs/4-own-data.md", "| RdTools, on the 93 cases it could answer | {0:.1f} points | {1:.0%} |"),
    ("own_data_faulty_weather.csv", "fit", "docs/4-own-data.md", "| Own data, faulty weather records | {0:.1f} points | {1:.0%} |"),
    ("page.csv", "page", "docs/6-the-page.md", "| **Page, from CSV to answer** | **{0:.2f} points** | **{1:.0%}** |"),
    ("page.csv", "command_line", "docs/6-the-page.md", "| Command line | {0:.2f} points | {1:.0%} |"),
    ("page.csv", "map", "docs/6-the-page.md", "| Global map alone | {0:.2f} points | {1:.0%} |")])
def test_known_answer_tables(file, who, page, row): assert row.format(*score(res(file), who)) in text(page)

def test_benchmark_table():
    b = res("benchmark.csv").pivot(index="model", columns="held_out", values="typical_error"); page = text("docs/2-the-model.md")
    for m, n in dict(hybrid_gp="**Physics + Gaussian process (used)**", neural_net="Neural network, 20 averaged", boosting="Gradient boosting", hybrid_nn="Physics + small neural network", gp="Gaussian process alone", hybrid="Physics + linear climate terms", forest="Random forest", ridge="Linear regression", mean="Always guess the average", raw="Published physics, no learning").items():
        s = "**" if m == "hybrid_gp" else ""; assert f"| {n} | {s}×{b.place[m]:.2f}{s} | {s}×{b.region[m]:.2f}{s} |" in page, n
    assert b.place.idxmin() == b.region.idxmin() == "hybrid_gp"

def test_yield_chain():
    e = res("../chain_rooftops.csv").error * 100; assert len(e) == 282 and f"{e.median():+.1f}%".replace("-", "−") in text("README.md") and f"{(e.abs() <= 10).mean():.0%} within 10%" in text("README.md")

def test_links_and_images_exist():
    for p in [R / "README.md", R / "CONTRIBUTING.md", *(R / "docs").glob("*.md")]:
        for u in re.findall(r"\]\(([^)#\s]+)", p.read_text()):
            if not u.startswith("http"): assert (p.parent / u).exists(), f"{p.name}: {u}"
