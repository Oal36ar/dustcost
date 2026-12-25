# 5. What a lost kWh is worth

**Finding.** If you export some of your solar at a lower price than you buy at, pricing dust at your average value per kWh overstates the loss: by about 70% for the middle customer in our test. Pricing each hour separately was typically within 3 to 4%.

## Why

In each hour, solar first covers your own use. What is left goes to the grid. Dust removes the last kWh of the hour, so it mostly removes exports.

![Dust removes the top of the daily curve, which is mostly sold to the grid](lost-kwh.png)

Example with made-up prices: a 50 kW roof in Dakar uses 40% of its solar on site, buys at 0.15 and sells at 0.04. Only about 5% of the energy lost to dust would have been used on site. A lost kWh costs 0.046, and the cheapest washing routine moves from every 30 days to every 73.

## What you can tell it

These options work with both `dustcost at` and `dustcost mine`.

| Option | Meaning |
|---|---|
| `--price` | What you pay for a kWh |
| `--sell-price` | What the grid pays you. Leave it out if it is the same |
| `--self-use 40` | Percent of your solar used on site, from your inverter app |
| `--use-per-day 60` | Or: electricity used on site, kWh a day |
| `--use-shape home` | When you use it: `home`, `business`, `constant` or `mixed` (default) |
| `--export-limit 10` | Most the grid accepts, kW. `0` means no export |
| `--netting year` | Net metering: exports cancel imports over an `hour` (default), `month` or `year` |
| `--dc-ac 1.5` | Panel kW per inverter kW. A full inverter hides dust, so that dust costs nothing |

The tool never guesses your country's rules. They change often and sources disagree, so it asks for the two prices on your bill.

## Test on real customers

We took the real hourly use of 160 customers in Portugal for 2013 and gave each a simulated solar system at Lisbon sized to 50, 100 or 200% of their yearly use. Prices were 0.20 to buy and 0.05 to sell. The true cost of dust used their real hourly use. The tool got only a typical daily shape plus one number.

| Middle error in money lost to dust | Free export | Limit: a third of panel size | No export |
|---|---|---|---|
| **Tool, self-use share known** | **2.6%** | **6.8%** | not possible |
| Tool, daily use known | 4.4% | 13.9% | 23.5% |
| Average price per kWh | 70% | 190% | 10x too high |
| Buy price for every kWh | 214% | 349% | 10x too high |

The target, set in advance, was 10% or less. It is met with free export, and with a limit if you know your self-use share. It is **missed** with a limit and only daily use, and with no export at all. There the tool reads low, and it tells you so.

One in ten customers is off by more than 16 to 20% even with free export, because their use does not follow a typical shape.

The shapes and the day-to-day spread came from 161 other customers in the same data. The test was run twice: after the first run we added the spread, chosen on those other customers.

## Limits

- The customers are Portuguese, both homes and businesses. Use in the Gulf, where air conditioning peaks with the sun, will differ. Your own self-use share corrects most of that.
- Prices are the same all day. Time-of-use prices are not supported yet.
- Batteries are not modelled. A battery raises the value of a lost kWh.
- With yearly netting and a file shorter than a year, only the days in the file are netted.

## Earlier work

An [NREL paper (2024)](https://doi.org/10.1016/j.renene.2024.120317) finds that in the mainland US, at inverter sizes typical today, undersized inverters hide at most about 1 percentage point of dust loss. It adds that smaller inverters could hide more. The [IEA fact sheet on soiling](https://iea-pvps.org/wp-content/uploads/2025/09/Fact-Sheet-Task-1316-Soiling.pdf) notes that constrained grids reduce the loss an owner sees. A quick search found no study that prices dust by self-use and export; that is not proof that none exists. We read these through search extracts, not in full.

Customer data: [UCI ElectricityLoadDiagrams20112014](https://archive.ics.uci.edu/ml/datasets/ElectricityLoadDiagrams20112014), in the hourly version by [Lai et al.](https://github.com/laiguokun/multivariate-time-series-data)

## Rebuild

Download `electricity.txt.gz` from the Lai et al. repository, then:

```bash
python scripts/load_shapes.py electricity.txt.gz
```

```bash
python scripts/money_check.py electricity.txt.gz
```
