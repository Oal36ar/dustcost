"""The page's engine (site/engine.js) against the Python it was ported from. Needs Node; skipped without it."""
import json, shutil, subprocess; from pathlib import Path
import numpy as np, pytest
from dustcost import money, owndata, readcsv
ROOT = Path(__file__).parents[1]; pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")

def js(code, data):
    r = subprocess.run(["node", "-e", "const D=require(process.argv[1]);const x=JSON.parse(require('fs').readFileSync(0,'utf8'));const F=a=>Float64Array.from(a,v=>v==null?NaN:v);const run=()=>{" + code + "};console.log(JSON.stringify(run()))", str(ROOT / "site/engine.js")], input=json.dumps(data), capture_output=True, text=True); assert r.returncode == 0, r.stderr; return json.loads(r.stdout)

def days(n, f, start="2024-01-01"): return "".join(f(str(d), i) for i, d in enumerate(np.datetime64(start) + np.arange(n)))
FILES = {
    "plain": "date,kwh\n" + days(60, lambda d, i: f"{d},{100 + i % 7}\n"),
    "washes": "date,kwh,cleaned\n" + days(60, lambda d, i: f"{d},{100 + i},{'yes' if i == 20 else ''}\n"),
    "decimal commas": "Datum/Date;Energy (kWh)\n" + days(60, lambda d, i: f"{d[8:]}.{d[5:7]}.{d[:4]};1.2{i:02d},5\n"),
    "month first": "Date,Production (Wh)\n" + days(60, lambda d, i: f"{d[5:7]}/{d[8:]}/{d[:4]},\"{(i + 9) * 1000:,}\"\n"),
    "hourly": "timestamp,yield mwh\n" + days(50, lambda d, i: "".join(f"{d} {h:02d}:00,{.001 * h}\n" for h in range(24))),
    "meter": "date,energy kwh\n" + days(60, lambda d, i: f"{d},{5000 + 40 * i + i % 5}\n"),
    "gaps": "\ufeffplant report\n\ndate\tkwh\tirradiance\n" + days(60, lambda d, i: "" if i in (5, 6) else f"{d}\t{'' if i == 9 else 80 - i / 9}\t{5 + i % 3}\n"),
    "negative": "date,kwh\n" + days(60, lambda d, i: f"{d},{-3 if i == 4 else 50 + i % 3}\n"),
    "monthly": "month date,kwh\n" + "".join(f"2024-{m:02d}-01,{3000 + m}\n" for m in range(1, 13)),
    "ambiguous": "date,kwh\n" + "".join(f"0{m}/0{m + 1}/2024,5\n" for m in (1, 2, 3, 4)),
    "no header": "2024-01-01,5\n2024-01-02,6\n2024-01-03,6\n", "short": "date,kwh\n", "no numbers": "date,kwh\n" + days(5, lambda d, i: f"{d},n/a\n"), "bad dates": "date,kwh\n" + "yesterday,4\ntoday,5\ntomorrow,6\n", "impossible date": "date,kwh\n2024-02-30,4\n2024-02-31,4\n2024-02-11,4\n"}

@pytest.mark.parametrize("name", FILES)
def test_reader_agrees(name):
    got = js("try{const r=D.readCsv(x);return {first:D.iso(r.first),kwh:[...r.kwh].map(v=>isNaN(v)?null:v),cleaned:[...r.cleaned],sun:r.sun&&[...r.sun].map(v=>isNaN(v)?null:v),notes:r.notes.length}}catch(e){if(!(e instanceof D.BadFile))throw e;return {error:e.message}}", FILES[name])
    try: r = readcsv.read(FILES[name])
    except readcsv.BadFile as e: assert got["error"].split(",")[0][:30].replace('"', "'") == str(e).split(",")[0][:30].replace('"', "'"); return
    assert "error" not in got, got; f = lambda v: np.array([np.nan if q is None else q for q in v], float)
    assert got["first"] == str(r["date"][0]); np.testing.assert_allclose(f(got["kwh"]), r["kwh"], atol=1e-9); assert got["cleaned"] == r["cleaned"].astype(int).tolist(); assert got["notes"] == len(r["notes"])
    if r["sun"] is None: assert got["sun"] is None
    else: np.testing.assert_allclose(f(got["sun"]), r["sun"])

@pytest.mark.parametrize("t", [dict(buy=.2), dict(buy=.2, sell=.05, self_use=.4), dict(buy=.2, sell=.05, use_kwh=60, shape="home"), dict(buy=.2, sell=.05, use_kwh=60, limit=0), dict(buy=.2, sell=.05, self_use=.5, limit=4), dict(buy=.2, sell=.05, use_kwh=60, netting="month"), dict(buy=.2, sell=.05, use_kwh=60, netting="year")])
def test_meter_agrees(t):
    rng = np.random.default_rng(1); D = 400; h = np.arange(24); g = np.maximum(np.sin((h - 6) / 12 * np.pi), 0) * 10 * rng.uniform(.3, 1, (D, 1)); out = np.stack([g * (1 - d) for d in money.GRID]); L = rng.uniform(0, .3, D)
    m = money.Meter(out, money.Tariff(**t), np.datetime64("2024-01-01") + np.arange(D), L); got = js("const t=x.t;D.checkTariff(t);const m=new D.Meter(x.out.map(F),t,D.parse('2024-01-01'),x.L);return [m.lost(d=>x.L[d]),...m.where(d=>x.L[d])]", dict(t={dict(self_use="selfUse", use_kwh="useKwh").get(k, k): v for k, v in t.items()}, out=out.reshape(33, -1).tolist(), L=L.tolist()))
    np.testing.assert_allclose(got, [float(m.lost(L))] + [float(v) for v in m.where(L)], rtol=1e-4, atol=1e-3)

def test_filter_equals_the_full_matrix():
    rng = np.random.default_rng(2); t = np.sort(rng.choice(400, 250, replace=False)).astype(float); doy = t % 365 + 1; sd = rng.uniform(.03, .1, 250); y = rng.normal(size=250); C = owndata._cov(t, sd, .05, doy)
    q, half, s = js("const g=D.gauss(F(x.t),x.doy,F(x.sd),.05);return [g.quad(F(x.y)),g.half,[...g.solve(F(x.y))]]", dict(t=t.tolist(), doy=doy.tolist(), sd=sd.tolist(), y=y.tolist())); a = np.linalg.solve(C, y)
    assert q == pytest.approx(y @ a, rel=1e-8); assert half == pytest.approx(np.linalg.slogdet(C)[1] / 2, rel=1e-8); np.testing.assert_allclose(s, a, rtol=1e-6, atol=1e-6)

def test_example_file_end_to_end():
    f = ROOT / "site/weather/10_-20.json"
    if not f.exists(): pytest.skip("run scripts/build_tiles.py first")
    a = js("const a=D.analyse(x);return {share:a.share,saves:a.saves,best:a.best,pays:a.pays}", dict(text=(ROOT / "examples/dakar_50kw_made_up.csv").read_text(), tile=json.loads(f.read_text()), lat=14.69, lon=-17.44, kwp=50, tilt=15, curve=dict(low=.1, mid=.2, high=.4), tariff=dict(buy=.15), washCost=30)); assert a["share"][0] < .076 < a["share"][2]; assert abs(a["share"][1] - .076) < .01; assert a["best"] == 30
