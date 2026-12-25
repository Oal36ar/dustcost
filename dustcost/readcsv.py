"""Read an owner's file of energy readings, however it was exported, or explain in plain words why it cannot be read."""
import csv, io, re
import numpy as np
DATE = ("date", "day", "time", "timestamp", "datetime", "period"); ENERGY = ("kwh", "mwh", "wh", "energy", "yield", "generation", "production", "output", "pv")
WASHED = ("cleaned", "washed", "cleaning", "clean", "wash"); SUN = ("irradiance", "irradiation", "insolation", "poa", "ghi")
YES = ("1", "true", "yes", "y", "x"); UNIT = dict(mwh=1000.0, kwh=1.0, wh=.001)

class BadFile(ValueError): pass

def _number(s, comma):
    s = re.sub(r"[^\d,.\-+eE]", "", s.strip())
    if not s or s in "-+.,": return np.nan
    if comma: s = s.replace(".", "").replace(",", ".")
    else: s = s.replace(",", "")
    try: return float(s)
    except ValueError: return np.nan

def _dates(raw):
    """Day of each row. Slash dates such as 03/04/2024 are read whichever way puts the days in steady order; if both ways fit, we ask."""
    m = [re.match(r"\s*(\d{1,4})[-/. ](\d{1,2})[-/. ](\d{1,4})", r) for r in raw]; bad = [i for i, x in enumerate(m) if not x]
    if len(bad) > .1 * len(raw): raise BadFile(f"I cannot read the dates, for example {raw[bad[0]]!r}. Please use year-month-day, such as 2024-03-31.")
    def build(order):
        out = []
        for x in m:
            if not x: out.append(np.datetime64("NaT")); continue
            v = dict(zip(order, x.groups())); y = int(v["y"]); y += 2000 if y < 100 else 0
            try: out.append(np.datetime64(f"{y:04d}-{int(v['m']):02d}-{int(v['d']):02d}"))
            except ValueError: return None
        return np.array(out, "datetime64[D]")
    if all(len(x.group(1)) == 4 for x in m if x): d = build("ymd"); c = [d] if d is not None else []
    else: c = [d for d in (build("dmy"), build("mdy")) if d is not None]
    if not c: raise BadFile("Some dates do not exist in the calendar. Please use year-month-day, such as 2024-03-31.")
    if len(c) == 2:
        jump = [np.median(abs(np.diff(np.unique(d[~np.isnat(d)])).astype(int))) if len(np.unique(d)) > 1 else 0 for d in c]
        if jump[0] == jump[1] and (c[0] != c[1]).any(): raise BadFile("I cannot tell day from month in these dates. Please use year-month-day, such as 2024-03-31.")
        return c[int(jump[1] < jump[0])]
    return c[0]

def read(text):
    """Returns dict(date, kwh, cleaned, sun, notes): one entry per calendar day, nan where there is no reading. sun is None without an irradiance column."""
    text = text.lstrip("\ufeff"); lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 3: raise BadFile("The file is empty or has only a line or two.")
    sep = max(";\t,", key=lambda s: np.median([l.count(s) for l in lines[:50]])); rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=sep)); notes = []
    words = lambda c: [w for w in re.split(r"[^a-z]+", c.lower()) if w]; has = lambda c, K: any(w in K for w in words(c))
    h = next((i for i, r in enumerate(rows[:30]) if any(has(c, DATE) for c in r) and any(has(c, ENERGY) for c in r)), None)
    if h is None: raise BadFile("I need a header line with a date column and an energy column, such as: date,kwh")
    head = rows[h]; col = lambda K, skip=(): next((i for i, c in enumerate(head) if has(c, K) and i not in skip), None)
    di = col(DATE); en = [i for i, c in enumerate(head) if has(c, ENERGY) and i != di and not has(c, SUN) and not has(c, WASHED)]
    if not en: raise BadFile("I need an energy column, such as: date,kwh")
    ei = next((i for i in en if "kwh" in words(head[i])), en[0]); wi, si = col(WASHED, (di, ei)), col(SUN, (di, ei)); used = [i for i in (di, ei, wi, si) if i is not None]
    if len(en) > 1: notes.append(f"Used the column {head[ei]!r} for energy.")
    body = [r for r in rows[h + 1:] if len(r) > max(di, ei) and r[di].strip()]
    if not body: raise BadFile("There are no rows under the header.")
    sample = [r[ei].strip() for r in body]; comma = sep != "," and any("," in v for v in sample) and not any(re.search(r",\d{3}\.\d|\.\d+$", v) and "," not in v.split(".")[-1] for v in sample)
    day = _dates([r[di] for r in body]); kwh = np.array([_number(r[ei], comma) for r in body]); u = next((u for u in UNIT if u in words(head[ei])), None)
    if u is None: notes.append(f"The column {head[ei]!r} has no unit, so I took it as kWh.")
    kwh = kwh * UNIT[u or "kwh"]; cell = lambda r, i: r[i].strip() if i is not None and i < len(r) else ""
    washed = np.array([cell(r, wi).lower() in YES for r in body]); sun = np.array([_number(cell(r, si), comma) for r in body]) if si is not None else None
    if not np.isfinite(kwh).any(): raise BadFile(f"The column {head[ei]!r} has no numbers in it.")
    ok = ~np.isnat(day); day, kwh, washed = day[ok], kwh[ok], washed[ok]; sun = sun[ok] if sun is not None else None; o = np.argsort(day, kind="stable"); day, kwh, washed = day[o], kwh[o], washed[o]; sun = sun[o] if sun is not None else None
    first, last = day[0], day[-1]; n = int((last - first).astype(int)) + 1; k = (day - first).astype(int); per = len(day) / len(np.unique(day))
    good = kwh[np.isfinite(kwh)]; rising = len(good) > 20 and (np.diff(good) >= 0).mean() > .98 and good[-1] > 5 * max(np.median(abs(np.diff(good))), 1e-9) and good[-1] > good[0]
    if len(np.unique(day)) > 1 and np.median(np.diff(np.unique(day)).astype(int)) >= 20: raise BadFile("These look like monthly totals. Dust shows up day by day, so I need daily readings; monthly totals cannot separate dust from weather.")
    out = np.full(n, np.nan)
    if rising:
        notes.append("The readings only ever go up, so I read them as a meter counter and took the daily differences."); end = np.full(n, np.nan)
        for i, v in zip(k, kwh): end[i] = v if np.isfinite(v) else end[i]
        out[1:] = np.diff(end)
    elif per > 1.5:
        notes.append(f"Added up about {per:.0f} readings a day into daily totals."); cnt = np.bincount(k, np.isfinite(kwh), n); out = np.where(cnt >= .8 * np.median(cnt[cnt > 0]), np.bincount(k, np.nan_to_num(kwh), n), np.nan)
    else:
        if per > 1: notes.append("Some days appear twice; I kept the last reading of each.")
        out[k] = kwh
    if (out < 0).any(): notes.append(f"Ignored {int((out < 0).sum())} days with negative energy."); out[out < 0] = np.nan
    w = np.bincount(k, washed, n) > 0; s = None
    if sun is not None and np.isfinite(sun).any(): s = np.bincount(k, np.nan_to_num(sun), n); s[np.bincount(k, np.isfinite(sun), n) == 0] = np.nan
    miss = int(np.isnan(out).sum())
    if miss: notes.append(f"{miss} of {n} days have no usable reading and were skipped.")
    return dict(date=np.arange(first, last + np.timedelta64(1, "D")), kwh=out, cleaned=w, sun=s, notes=notes)
