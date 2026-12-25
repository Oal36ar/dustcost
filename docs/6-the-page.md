# 6. The page: your file, checked in your browser

**Finding.** A web page with no server can run nearly the full dust model on your own readings. On 134 cases with a known answer, its middle miss was 1.4 percentage points, against 1.3 for the command line. The price is a slightly narrow range.

## What it does

Open a CSV of daily kWh on the [map page](../site/index.html). The page returns the energy and money lost to dust, whether washing pays, and an 80% range on each. **The file is read on your device and never sent anywhere.** The browser downloads only the weather for your part of the world: one file of about 0.2 MB, covering 10 by 10 degrees.

The price panel also takes a selling price, an export limit, self-use and net metering, as in [chapter 5](5-value-of-a-kwh.md).

## What is simpler than the command line

| | Command line | Page |
|---|---|---|
| Sunlight | Hourly satellite | Daily satellite, spread over the day by geometry |
| Temperature | Hourly | Monthly average |
| Rain and dust | 0.5° and 0.4° grid | 1° grid; dust in 3-day averages |
| Dates | From 2001 | January 2023 to 29 September 2026 |
| Dust fit | 800 histories | The same method, 800 histories |

The fit runs in 1 to 2 seconds for a year of data. The Python version factors a matrix with a row for every day. The page uses a Kalman filter, which gives the same numbers with far less work.

## Test 1: known dust

Real output from held-back US roofs in wet climates, plus a dust loss we know, built from the weather of eight dusty places. All targets were set before the run, and it was run once.

| 134 cases, middle true loss 6.0% | Middle miss | 80% range held the truth |
|---|---|---|
| Command line | 1.26 points | 90% |
| Page engine, same inputs as the command line | 1.23 points | 90% |
| **Page, from CSV to answer** | **1.42 points** | **81%** |
| Global map alone | 1.84 points | 90% |

- **Targets:** the port within 0.3 points of the Python (it was 0.08); the page within 2.0 points with a range that holds 75 to 85% of the time. All met.
- **Never-washed systems are harder:** middle miss 2.6 points, and the range held only 71% of the time.
- **It leans low**, by 1.3 points on average, as the command line does.
- **One in ten** page answers differs from the command line by more than 2.2 points.

These cases are not the ones in chapter 4, so compare within this table only.

## Test 2: the price of a lost kWh

Twelve cities, five tariffs, page against command line. The middle difference was 0.8% and the largest 4.0%. The target was 5% for the middle one. This checks that the two agree. How well either matches real customers is in [chapter 5](5-value-of-a-kwh.md).

## Limits

- All real roofs in the test are American. No plant from Africa or the Gulf has been tested.
- New dates need a rebuild of the weather files.
- Weather covers 50°S to 65°N. Of the 6,015 cities in the search box, only Murmansk and Norilsk fall outside it.

## Rebuild

`DATA` is the folder filled by `scripts/fetch_global.py`, with the plant files from `scripts/fetch_plants.py`.

```bash
FROM=2026-01-01 TO=2026-10-01 python scripts/fetch_global.py DATA/2026 pm10 pm2_5
```

```bash
python scripts/build_tiles.py DATA site
```

```bash
python scripts/browser_check.py DATA 144 0/1 build/page.json && python scripts/browser_check.py score build/page.json
```

```bash
python scripts/browser_money.py 0/1
```

The published run was split into four parts (`0/4` to `3/4`). The split changes how record lengths are dealt out, so use the same split to get the same numbers.
