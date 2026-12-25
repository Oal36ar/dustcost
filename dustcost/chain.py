"""From sunlight to kWh, one yield driver at a time.

    flat sunlight > tilt or tracking > reflection > heat > wiring, shade and mismatch > ageing > inverter > clipping > downtime > dust

Every step is kept separate, in kWh per installed kW, so a reader can see what each driver costs. The physics is pvlib's.
Every default below is a published value; none is tuned to the plants we test on.
"""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from .model import default_tilt

# PVWatts v5 default losses (Dobos 2014, NREL/TP-6A20-62641), without its 2% for dust (modelled here) and 3% downtime (its own step).
SYSTEM_LOSSES = dict(shading=.03, mismatch=.02, wiring=.02, connections=.005, light_induced=.015, nameplate=.01)

@dataclass
class System:
    lat: float
    lon: float
    kwp: float = 1.0                  # size of the panels, kW DC
    tilt: float = None                # degrees from flat; None picks a sensible angle for the latitude
    azimuth: float = None             # direction the panels face: 90 east, 180 south, 270 west; None faces the equator
    tracking: bool = False            # one axis, running north-south, following the sun from east to west
    mount: str = "ground"             # "ground" or "roof"; a roof lets panels run hotter
    heat: float = -0.0035             # power change per degree C above 25; read it from the panel's datasheet
    dc_ac: float = 1.2                # panel kW per inverter kW
    system_loss: float = 1 - float(np.prod([1 - v for v in SYSTEM_LOSSES.values()]))
    inverter: float = 0.96            # PVWatts v5 nominal efficiency
    downtime: float = 0.03            # PVWatts v5
    age: float = 0.0                  # years since installation
    ageing: float = 0.005             # lost per year (median, Jordan & Kurtz 2013)
    gcr: float = 0.35                 # trackers: panel width / row spacing
    max_angle: float = 60.0           # trackers

    def __post_init__(self):
        if not -90 <= self.lat <= 90: raise ValueError("lat must be between -90 and 90")
        if self.kwp <= 0: raise ValueError("kwp must be more than 0")
        if self.mount not in ("ground", "roof"): raise ValueError("mount must be 'ground' or 'roof'")
        if self.tilt is None: self.tilt = float(default_tilt(self.lat))
        if self.azimuth is None: self.azimuth = 180.0 if self.lat >= 0 else 0.0
        if not 0 <= self.tilt <= 90: raise ValueError("tilt must be between 0 and 90")

STEPS = ("sunlight", "tilt", "reflection", "heat", "system", "ageing", "inverter", "clipping", "downtime", "dust")
LABELS = dict(sunlight="Sunlight on flat ground", tilt="Tilt or tracking", reflection="Reflection off the glass", heat="Heat",
              system="Wiring, shade, mismatch", ageing="Ageing", inverter="Inverter", clipping="Inverter limit reached", downtime="Downtime", dust="Dust")

ANGLES = np.arange(0, 91, 5.0)

@lru_cache(1)
def _diffuse_seen():
    """Marion (2017) integrals at a few tilts; interpolating between them avoids a slow, memory-hungry sum for every hour."""
    import pvlib
    m = [pvlib.iam.marion_diffuse("physical", a) for a in ANGLES]
    return np.array([x["sky"] for x in m], float), np.nan_to_num(np.array([x["ground"] for x in m], float))

def run(weather, s, dust=0.0):
    """Hourly kWh per kW after each driver. `dust` is the share of light blocked: one number, or one per hour.
    Returns a DataFrame with a column per step (what is LEFT after it) in the order of STEPS."""
    import pandas as pd, pvlib
    w, mid = weather, weather.index + pd.Timedelta("30min")                     # sun position at the middle of each hour
    sun = pvlib.solarposition.get_solarposition(mid, s.lat, s.lon); sun.index = w.index
    zen, az = sun["apparent_zenith"], sun["azimuth"]
    if s.tracking:
        t = pvlib.tracking.singleaxis(zen, az, axis_tilt=0, axis_azimuth=180, max_angle=s.max_angle, backtrack=True, gcr=s.gcr)
        tilt, face = t["surface_tilt"].fillna(0), t["surface_azimuth"].fillna(180)
    else: tilt, face = s.tilt, s.azimuth
    # direct sunlight is rebuilt from the horizontal parts so that a low sun cannot inflate it
    cz = np.cos(np.radians(sun["zenith"])); beam = (w["ghi"] - w["dhi"]).clip(lower=0)
    extra = pvlib.irradiance.get_extra_radiation(mid); extra = pd.Series(np.asarray(extra), w.index)
    dni = (beam / cz.clip(lower=0.065)).clip(upper=extra).where(cz > 0, 0)
    aoi = pvlib.irradiance.aoi(tilt, face, zen, az)
    p = pvlib.irradiance.get_total_irradiance(tilt, face, zen, az, dni, w["ghi"], w["dhi"], dni_extra=extra, albedo=w["albedo"], model="haydavies")
    direct, diffuse = p["poa_direct"].fillna(0), p["poa_diffuse"].fillna(0)
    sky, ground = (np.interp(tilt, ANGLES, v) for v in _diffuse_seen())         # share of sky light and ground light not reflected
    seen = direct * pvlib.iam.physical(aoi).fillna(0) + p["poa_sky_diffuse"].fillna(0) * sky + p["poa_ground_diffuse"].fillna(0) * ground
    par = pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["pvsyst"]["freestanding" if s.mount == "ground" else "semi_integrated"]
    cell = pvlib.temperature.pvsyst_cell(direct + diffuse, w["temp"], wind_speed=1.0, **par)
    k = 1e-3; ok = w["ghi"].notna() & w["temp"].notna(); o = {}
    o["sunlight"] = w["ghi"] * k; o["tilt"] = (direct + diffuse) * k; o["reflection"] = seen * k
    o["heat"] = o["reflection"] * (1 + s.heat * (cell - 25)).clip(lower=0)
    o["system"] = o["heat"] * (1 - s.system_loss)
    o["ageing"] = o["system"] * (1 - s.ageing) ** s.age
    limit = 1 / s.dc_ac / s.inverter                                            # DC power at which the inverter is full
    def ac(dc):
        full = pvlib.inverter.pvwatts(dc, limit, s.inverter)
        eff = full / dc.clip(upper=limit).where(dc > 0)                         # efficiency, before the limit bites
        return (dc * eff).fillna(0), full.fillna(0)
    o["inverter"], o["clipping"] = ac(o["ageing"])
    o["downtime"] = o["clipping"] * (1 - s.downtime)
    o["dust"] = ac(o["ageing"] * (1 - dust))[1] * (1 - s.downtime)              # dust on a full inverter costs nothing
    return pd.DataFrame(o)[list(STEPS)].where(ok)

def inverter_out(dc, s):
    """kWh per kW after the inverter, for DC energy per hour `dc`. Same rule as run()."""
    import pvlib
    limit = 1 / s.dc_ac / s.inverter; full = pvlib.inverter.pvwatts(np.asarray(dc, float), limit, s.inverter); return np.nan_to_num(full)

def waterfall(hours, s):
    """Yearly average, kWh per kW: a list of (step, change, what is left)."""
    t = hours.dropna(); left = t.mean() * 8766; prev = 0; out = []
    for n in STEPS: out.append((n, float(left[n] - prev), float(left[n]))); prev = left[n]
    return out

def daily(hours, s, step="dust"):
    """kWh per local day for the whole system. The day follows the sun (longitude / 15), close to local time without daylight saving."""
    import pandas as pd
    x = hours[step] * s.kwp; x.index = (x.index + pd.Timedelta(hours=round(s.lon / 15))).tz_localize(None)
    return x.resample("D").sum(min_count=20)
