"""What a lost kWh is worth. Dust takes the last kWh of each hour, and that is usually the one you would have exported.

Each hour, solar first covers your own use (worth the price you buy at), then goes to the grid (worth the price you sell at), and whatever the grid refuses is worth nothing.
So the money lost to dust is value(clean) - value(dusty), hour by hour, not kWh times an average price.
"""
from dataclasses import dataclass
import numpy as np

# Average hourly use through the day, 1 = the daily average. From real customers in Portugal, 2012-2014 (scripts/load_shapes.py)
SHAPES = dict(
    home=(1.03, 0.90, 0.80, 0.73, 0.70, 0.69, 0.68, 0.76, 0.89, 0.94, 0.95, 1.01, 1.04, 0.95, 0.94, 0.93, 0.92, 0.98, 1.15, 1.41, 1.50, 1.49, 1.39, 1.22),   # 28 customers
    business=(0.58, 0.50, 0.48, 0.47, 0.46, 0.48, 0.56, 0.69, 0.82, 1.06, 1.27, 1.35, 1.36, 1.37, 1.38, 1.38, 1.39, 1.40, 1.39, 1.36, 1.31, 1.23, 0.99, 0.72),   # 41 customers
    mixed=(0.78, 0.71, 0.67, 0.65, 0.63, 0.66, 0.74, 0.83, 0.91, 1.05, 1.13, 1.17, 1.19, 1.16, 1.16, 1.17, 1.17, 1.19, 1.24, 1.28, 1.27, 1.23, 1.10, 0.91),   # 161 customers
    constant=(1.0,) * 24,
)
SPREAD = 0.25                            # day-to-day spread of use around that shape (upper quarter of the same customers; it scored best on them)
STEPS = np.exp(SPREAD * np.array([-1.282, -.524, 0, .524, 1.282])); STEPS /= STEPS.mean()
GRID = np.linspace(0, .8, 33)            # dust levels worked out in advance; between them we interpolate
PERIODS = ("hour", "month", "year")

@dataclass
class Tariff:
    buy: float                           # what a kWh from the grid costs you
    sell: float = None                   # what the grid pays for one; None = same as buy
    self_use: float = None               # share of your solar used on site, 0 to 1
    use_kwh: float = None                # or: electricity used on site per day, kWh
    shape: str = "mixed"
    limit: float = None                  # most the grid accepts, kW; 0 = no export allowed
    netting: str = "hour"                # exports cancel imports within the same hour, month or year

    def __post_init__(self):
        if self.sell is None: self.sell = self.buy
        if self.buy < 0 or self.sell < 0: raise ValueError("prices cannot be negative")
        if self.self_use is not None and not 0 <= self.self_use <= 1: raise ValueError("self-use must be between 0 and 100%")
        if self.use_kwh is not None and self.use_kwh < 0: raise ValueError("electricity use cannot be negative")
        if self.self_use is not None and self.use_kwh is not None: raise ValueError("give the self-use share or the daily use, not both")
        if self.limit is not None and self.limit < 0: raise ValueError("the export limit cannot be negative")
        if self.shape not in SHAPES: raise ValueError(f"shape must be one of {', '.join(SHAPES)}")
        if self.netting not in PERIODS: raise ValueError(f"netting must be one of {', '.join(PERIODS)}")
        if self.simple: return
        if self.self_use is None and self.use_kwh is None: raise ValueError("I also need to know how much solar you use on site: give the self-use share, or the electricity used per day")
        if self.limit == 0 and self.use_kwh is None: raise ValueError("with no export allowed you use all the solar you deliver, so the self-use share says nothing. Give the electricity used per day instead")
        if self.netting != "hour" and self.use_kwh is None: raise ValueError("with monthly or yearly netting I need the electricity used per day, because the credits depend on it")

    @property
    def simple(self): return self.sell == self.buy and self.limit is None

def hourly_table(hours, s, days, step="ageing"):
    """Clean and dusty output: kWh in each hour, shape (dust levels, days, 24), in local sun time. The inverter limit is applied after the dust."""
    import pandas as pd
    from . import chain
    x = hours[step]; x = x.copy(); x.index = (x.index + pd.Timedelta(hours=round(s.lon / 15))).tz_localize(None); want = pd.DatetimeIndex(np.repeat(np.asarray(days).astype("datetime64[ns]"), 24) + np.tile(np.arange(24), len(days)).astype("timedelta64[h]"))
    g = x.reindex(want).values; return np.stack([chain.inverter_out(g * (1 - d), s) for d in GRID]).reshape(len(GRID), len(days), 24) * s.kwp * (1 - s.downtime)

def _at(table, loss):
    """Read a (dust levels, days) table at loss (days, ...)."""
    v = np.clip(np.asarray(loss) / GRID[1], 0, len(GRID) - 1 - 1e-6); k = v.astype(int); w = v - k; d = np.arange(table.shape[1]).reshape((-1,) + (1,) * (v.ndim - 1)); return table[k, d] * (1 - w) + table[k + 1, d] * w

class Meter:
    """The electricity meter: turns hourly output into money. out: (dust levels, days, 24) kWh. dusty: usual loss per day, so that a self-use share read from an app matches real, dusty output.
    load: real use (days, 24) if known; otherwise a typical shape scaled to fit the tariff."""
    def __init__(self, out, tariff, dates, dusty=None, load=None):
        self.t = t = tariff; out = np.nan_to_num(out); D = out.shape[1]; dusty = np.zeros(D) if dusty is None else dusty; self.out = out.sum(2)
        real = np.stack([_at(out[:, :, h], dusty) for h in range(24)], 1); shape = np.array(SHAPES[t.shape]) / 24
        def split(g, use):       # solar used on site and solar exported, averaged over quiet and busy days
            def one(k): used = np.minimum(g, use * k); left = g - used; return used, left if t.limit is None else np.minimum(left, t.limit)
            v = [one(k) for k in ((1.0,) if load is not None else STEPS)]; return sum(x[0] for x in v) / len(v), sum(x[1] for x in v) / len(v)
        if load is not None: use = load
        else:
            if t.simple and t.use_kwh is None and t.self_use is None: kwh = np.inf
            elif t.use_kwh is not None: kwh = t.use_kwh
            else:
                def share(k): u, e = split(real, shape * k); return u.sum() / max((u + e).sum(), 1e-12)
                lo, hi = 0., max(real.sum(1).max() * 50, 1e-9)
                for _ in range(60): mid = (lo + hi) / 2; lo, hi = (mid, hi) if share(mid) < t.self_use else (lo, mid)
                kwh = hi
            use = np.full((D, 24), np.inf) if kwh == np.inf else np.broadcast_to(shape * kwh, (D, 24))
        self.load = use; self.used, self.sold = (x.sum(2) for x in split(out, use[None])); dates = np.asarray(dates).astype("datetime64[D]")
        if t.netting == "month": self.period = np.unique(dates.astype("datetime64[M]"), return_inverse=True)[1]
        else: self.period = np.arange(D - 1, -1, -1) // 365 if t.netting == "year" else np.arange(D)
        self.value0 = self.value(np.zeros(D))

    def value(self, loss):
        """Money earned over the whole record. loss: (days,) or (days, histories)."""
        used, sold = _at(self.used, loss), _at(self.sold, loss)
        if self.t.netting != "hour":            # credits: exports pay for imports at the full price until they run out
            add = lambda v: np.stack([v[self.period == k].sum(0) for k in range(self.period.max() + 1)]); total, need = add(used + sold), add(self.load.sum(1)); need = need.reshape((-1,) + (1,) * (total.ndim - 1)); used = np.minimum(total, need); sold = total - used
        return self.t.buy * used.sum(0) + self.t.sell * sold.sum(0)

    def lost(self, loss): return self.value0 - self.value(loss)

    def where(self, loss):
        """Of the energy the panels lose to dust: kWh you would have used, exported, and had refused by the grid."""
        d = lambda t: (t[0].sum(0) - _at(t, loss).sum(0)); u, e, a = d(self.used), d(self.sold), d(self.out); return u, e, np.maximum(a - u - e, 0)
