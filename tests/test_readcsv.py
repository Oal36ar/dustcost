import numpy as np, pytest
from dustcost.readcsv import read, BadFile
D = np.arange("2024-01-10", "2024-04-10", dtype="datetime64[D]"); K = 20 + 5 * np.sin(np.arange(len(D)))
def make(fmt=str, val=lambda v: f"{v:.2f}", head="date,kwh", sep=","): return "\n".join([head.replace(",", sep)] + [fmt(d) + sep + val(k) for d, k in zip(D, K)])
dmy = lambda d: "/".join(str(d).split("-")[::-1]); mdy = lambda d: "/".join(str(d).split("-")[1:] + str(d).split("-")[:1])

@pytest.mark.parametrize("text", [make(), make(dmy), make(mdy), "\ufeffMy plant export\nSerial,123\n" + make(head="Date,PV Yield (kWh)"), make(sep=";", val=lambda v: f"{v:.2f}".replace(".", ",")),
    make(head="Day,Energy (Wh)", val=lambda v: f"{v * 1000:.0f}"), make(head="Day,Energy (MWh)", val=lambda v: f"{v / 1000:.6f}"), make(val=lambda v: f'"{v:.2f} kWh"')])
def test_formats(text):
    r = read(text); assert r["date"][0] == D[0] and len(r["kwh"]) == len(D) and np.allclose(r["kwh"], K, atol=.011)

def test_meter_counter_hourly_gaps_and_washes():
    r = read("date,total kwh\n" + "\n".join(f"{d},{v:.2f}" for d, v in zip(D, 1000 + np.cumsum(K)))); assert np.isnan(r["kwh"][0]) and np.allclose(r["kwh"][1:], K[1:], atol=.02)
    r = read("time,kwh\n" + "\n".join(f"{d} {h:02d}:00,{k / 24:.4f}" for d, k in zip(D, K) for h in range(24))); assert np.allclose(r["kwh"], K, atol=.01)
    r = read("date,kwh,cleaned\n" + "\n".join(f"{d},{k:.2f},{'yes' if i == 7 else ''}" for i, (d, k) in enumerate(zip(D, K)) if i != 5)); assert np.isnan(r["kwh"][5]) and r["cleaned"].sum() == 1 and r["cleaned"][7] and any("skipped" in n for n in r["notes"])

@pytest.mark.parametrize("text,word", [("", "empty"), ("a,b\n1,2\n3,4\n", "header"), ("date,kwh\nfoo,1\nbar,2\nbaz,3\n", "dates"), ("date,kwh\n" + "\n".join(f"2024-{m:02d}-01,{300 + m}" for m in range(1, 13)), "monthly"),
    ("date,kwh\n2024-01-01,300\n2024-02-01,280\n2024-03-01,310\n", "monthly"), ("date,kwh\n2024-02-31,1\n2024-02-30,2\n", "calendar"), ("date,kwh\n01/02/2024,5\n02/01/2024,6\n", "day from month"), (make(val=lambda v: "n/a"), "no numbers")])
def test_clear_errors(text, word):
    with pytest.raises(BadFile, match=word): read(text)
