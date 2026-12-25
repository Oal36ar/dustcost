# dustcost

**What does it cost to leave solar panels dirty, anywhere on Earth?**

Dust settles on panels, blocks light, and nobody sends a bill for it. This project estimates that bill for any place on land, narrows it with your own meter readings, and says when washing pays. Every answer comes with a range.

![World map of the share of solar energy lost to dust if panels are never washed](docs/world.png)

## What we found

1. **In dry, dusty places, dust can be the largest loss an owner controls.** Our middle estimate for never-washed panels is 37% a year in Dubai (range 19 to 72) and 18% in Niamey (11 to 32), against 2% in London. Washing monthly cuts Dubai to 8%.
2. **Dust physics needs learning, and learning travels better with physics.** Published dust equations missed field readings by a factor of 7.4. With learned corrections they missed by 1.9, at new places and in new regions. A neural network without the physics matched that at new places (1.9) but not in new regions (2.2). [The model](docs/2-the-model.md)
3. **Your own meter can show the loss.** From daily kWh alone, the middle miss was 1.5 percentage points on 145 cases with a known answer. [Your own data](docs/4-own-data.md)
4. **A lost kWh is often worth less than you think.** Dust takes the last kWh of each hour, and that is usually one you would have sold, not used. [What a lost kWh is worth](docs/5-value-of-a-kwh.md)

**Main limit: no plant in Africa or the Gulf has been tested yet.** All real test systems are American. [All tests, including the failures](docs/7-evidence-and-limits.md)

## Try it

**In the browser:** a map, export prices, and a check of your own CSV. Your file never leaves your device.

```bash
python3 -m http.server -d site
```

**On the command line:** Python 3.10 or newer, no API key.

```bash
pip install .
```

What does dust cost at a place?

```bash
dustcost at 14.69 -17.44 --kwp 100 --price 0.15 --clean-cost 55
```

What did it cost *my* system?

```bash
dustcost mine examples/dakar_50kw_made_up.csv 14.69 -17.44 --kwp 50 --tilt 15 --price 0.15 --wash-cost 30 --currency USD --report report.html
```

Where does the rest of my energy go?

```bash
dustcost yield 25.2 55.3 --kwp 10 --roof --clean-every 30
```

If you sell power to the grid, add `--sell-price 0.04 --self-use 40`. If you have one real reading, add `--measured 30 9` (9% lost on a 30-day washing cycle). The [notebook](examples/own_data.ipynb) walks through a full example.

## How it works

`money = Σ over hours of ( sunlight × tilt × heat × dust × other losses ) × what that kWh is worth in that hour`

| Yield driver | How it is handled | Chapter |
|---|---|---|
| Sunlight, tilt, tracking, heat | pvlib physics on NASA satellite weather | [1. Yield drivers](docs/1-yield-drivers.md) |
| Dust | Dust physics with a Gaussian process, learned from 43 field readings | [2. The model](docs/2-the-model.md) |
| | Checked on 292 US roofs. It failed, and was corrected | [3. The dust check](docs/3-dust-check.md) |
| | Fitted to your readings with 800 possible dust histories | [4. Your own data](docs/4-own-data.md) |
| Export rules | Each hour priced by self-use, selling price, limits and net metering | [5. What a lost kWh is worth](docs/5-value-of-a-kwh.md) |
| All of it, with no server | The same model in JavaScript | [6. The page](docs/6-the-page.md) |
| Every test, passed or failed | | [7. Evidence and limits](docs/7-evidence-and-limits.md) |

Papers and data sources are in [References](docs/references.md).

## How accurate is it?

| Question | Result |
|---|---|
| Dust loss at a place it has never seen | Typically off by a factor of 1.9; the 80% range held 82% of the time |
| Dust loss from an owner's daily kWh | 1.5 points off in the middle case; the range held 83% of the time |
| The same, in the browser | 1.4 points on a different set of cases; the range held 81% |
| Yearly output of 282 unseen US roofs | −0.9% middle error; 56% within 10% |
| Money lost, when some solar is exported | 2.6% middle error with your self-use share; **23.5% where export is banned** |

Use it to screen sites and plan washing. Never use it to settle a contract.

## Help wanted: one honest measurement

One reading helps more than code. Most wanted: daily kWh with wash dates from a plant in the Gulf or Africa, or a clean panel compared with a dirty one anywhere. See [Contributing](CONTRIBUTING.md).

## Reproduce

Run the tests:

```bash
pip install -e ".[dev,train]" && pytest
```

Redraw the figures from the results stored here:

```bash
python scripts/figures.py
```

Rebuild the model, the map and the page's weather from public data (about 8 GB of disk and half an hour or more on 4 processors):

```bash
bash scripts/reproduce.sh ../dustcost_data
```

Each chapter ends with the commands for its own tests.

## Cite and reuse

Citation details are in [`CITATION.cff`](CITATION.cff). Code is MIT. Data keeps its providers' terms, so check them before commercial use: Copernicus Atmosphere Monitoring Service, Open-Meteo, NASA POWER, PVDAQ, GeoNames and Natural Earth.
