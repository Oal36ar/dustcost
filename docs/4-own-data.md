# 4. Your own data

```bash
dustcost mine FILE.csv LAT LON --kwp 50 --price 0.15 --wash-cost 30 --report report.html
```

You give daily energy readings. You get the money and energy lost to dust, whether washing pays, and an 80% range on each. The file stays on your computer; only the location and dates are used to fetch public weather data.

## What the file needs

| You have | What you get |
|---|---|
| Monthly bills | Refused. Monthly totals cannot separate dust from weather |
| Daily kWh, 45 days or more (90+ is better) | Dust loss, faults, and whether to wash |
| The same plus a `cleaned` column (`yes` on wash days) | A tighter answer, and what each wash was worth |
| The same plus `irradiance` (kWh/m² a day on the panels) | Your sensor replaces satellite sunlight |

The reader accepts common date styles, decimal commas, Wh/kWh/MWh, hourly rows and running meter counters. If it cannot read a file, it says why.

## How it works

`log(actual ÷ expected) = size error + ageing + season + slow drift + dust + daily noise`

Expected energy comes from [the yield chain](1-yield-drivers.md). Dust builds up daily and falls when it rains or you wash. The dust rate starts at the global model's estimate and may change through the record. The program keeps 800 possible dust histories and moves them towards your data (sequential Monte Carlo). Everything else is solved exactly for each history.

## Test 1: can it find dust we put there?

![Dust found against dust put in, and the miss of three methods on the same cases](own-data.png)

We took real daily output from US roofs in wet climates and added a dust loss we knew, built from the real dust and rain of 8 dusty places. The roofs and places were not used to set the model. Half the cases also had faulty weather records: 30% of rain days missing, and dust off by about 1.6x for weeks at a time.

| 145 cases each | Middle miss | 80% range held the truth |
|---|---|---|
| **Own data** | **1.5 points** | **83%** |
| Own data, faulty weather records | 1.5 points | 79% |
| Global model alone | 2.3 points | 92% |
| RdTools, on the 93 cases it could answer | 4.2 points | 52% |

The targets, set in advance, were 1.5 points and 75 to 85%. Both are met, the first only just. The middle true loss was 7.3%.

- **Never-washed systems are harder:** middle miss 3.5 points, against 1.0 for washed ones.
- **It leans low**, by 1.5 points on average, mostly when dust is far heavier than the global model expects.
- **Two-year files:** the range held only 72% of the time, so it is a little too narrow there.
- **Correction:** until 25 December 2026 this table said 5.1 points and 29% for RdTools. We had read its low estimate as its middle one.
- **On those same 93 cases** ours missed by 1.5 points and held the truth 83% of the time, and was the closer of the two in 78% of them.
- **The RdTools comparison favours us.** The added dust follows the same kind of physics our model uses, and RdTools is designed for cleaner plant data than roofs with satellite sunlight. RdTools remains a good choice for a plant with its own sensors.

## Test 2: real dust, nothing added

Real roofs in dry US climates: does the fitted recovery after rain match the measured one? These 54 roofs were scored once, after the model was final. The model did see the same readings when fitting, so this checks consistency; it is not a forecast.

| Dry spell before the rain | Rains | Measured recovery | Fitted | Global model alone |
|---|---|---|---|---|
| 21 to 60 days | 78 | +3.0% (1.1 to 5.3) | +2.1% | +1.7% |
| Over 60 days | 40 | +6.6% (3.9 to 9.4) | +5.2% | +3.3% |

## Test 3: one real plant, partly passed

Arbuckle, California, 893 kW. In 2018 its daily peak slid from about 690 kW to between 530 and 600 kW over the dry summer, then returned to 705 kW with the October rain.

![Daily output, the fit and rain at Arbuckle, March 2018 to January 2019](plant.png)

*The July dip is not dust: it came fast and ended without rain. We do not know its cause. The brown line is what the fit calls dust, and it recovers less than the plant did in October.*

Our first version missed this. It assumed one dust rate for the whole record, and passed Test 1 anyway because the test made the same assumption. We rebuilt it to let the rate change, so this plant is no longer an untouched test.

The final version sees the season but still reads low: 2.4% on average for 2018 to 2020 (0.9 to 4.7), against 7.6% from RdTools (3.5 to 15.5). The ranges overlap, but the middle values disagree. The truth is unknown: RdTools also reported about 7% on roofs in wet climates, where little dust is expected. After three big rains output rose 12% on average, and the fit explained 3%.

## Limits

- All real test systems are American. No plant from Africa or the Gulf has been tested.
- Haze also dims sunlight, and satellites partly miss it. Some haze may be counted as dust.
- Satellite dust starts in August 2022. Earlier dates use the usual dust for the time of year.
- To be certain, wash one row and compare it with its neighbour for a week.

`examples/dakar_50kw_made_up.csv` is a made-up file with a true loss of 7.6%. The tool answers 7.3% (6.1 to 9.0).

## Rebuild

`DATA` is the folder filled by `scripts/fetch_global.py`, with the plant files from `scripts/fetch_plants.py`.

```bash
python scripts/own_data_check.py DATA DATA/pvdaq/rooftops.csv test 150 0/1 build/own.json
```

```bash
python scripts/own_data_score.py build/own.json
```

The published run used `SEED=9000`, split into three parts. Add `-hard` to `test` for faulty weather records. `own_data_dry_roofs.py` and `own_data_plant.py` run Tests 2 and 3.
