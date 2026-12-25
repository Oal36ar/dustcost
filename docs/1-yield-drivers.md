# 1. Yield drivers: from sunlight to kWh

**Finding.** With published default settings and free satellite weather, the chain predicts the yearly output of 282 unseen US rooftops with a middle error of −0.9%. A single roof can still be far off: 56% land within 10%, and 81% within 20%. That remaining error belongs to each roof and repeats every year, so it has to be learned from the owner's own data.

![What each driver costs in Dubai, and prediction error on 282 rooftops](yield-drivers.png)

## The chain

Each step multiplies what the step before left over.

| Driver | How it is calculated | Setting |
|---|---|---|
| Sunlight | NASA POWER hourly satellite data, about 100 km grid | none |
| Tilt or tracking | Hay-Davies sky model; one-axis tracker with backtracking | yours, or a sensible angle for the latitude |
| Reflection | Fresnel glass model for direct, sky and ground light | none |
| Heat | PVsyst cell temperature, ground or roof mounted | −0.35% per °C, or your datasheet's value |
| Wiring, shade, mismatch | PVWatts v5 defaults, without their 2% for dust | 9.6% |
| Ageing | 0.5% a year | age of the system |
| Inverter and its limit | PVWatts v5 inverter | 96%, 1.2 kW of panels per kW of inverter |
| Downtime | PVWatts v5 | 3% |
| Dust | This project's model | cleaning interval |

The physics is [pvlib](https://pvlib-python.readthedocs.io)'s. Dust is applied before the inverter limit, because dust on a panel whose inverter is already full costs nothing.

## Test against real plants

Data: [PVDAQ](https://oedi-data-lake.s3.amazonaws.com/pvdaq/csv/systems_20250729.csv), a public US archive. We fixed the settings, data rules and pass marks before looking at results. Days when a plant was stopped or snow-covered are left out.

**Rooftops.** 300 drawn at random from 1,349 eligible; 292 had usable data. Ten were set aside for debugging (nine had enough days to score) and 282 were scored once. Pass mark: middle error within 10%. **Passed.**

| | Middle error | Within 10% | Within 20% |
|---|---|---|---|
| Yield chain with dust | −0.9% | 56% | 81% |
| Yield chain without dust | +3.2% | 57% | 82% |
| Old method: flat 80% factor | +7.3% | 51% | 77% |

**Metered plants.** Pass mark: within 10% in every year. **Not met: 18 of 24 plant-years passed.**

| Plant | Years within 10% | Range of error | What the misses look like |
|---|---|---|---|
| Kersey, Colorado, tracker, 4.7 MW | 6 of 6 | −2% to +9% | |
| Arbuckle, California, fixed, 0.9 MW | 7 of 9 | −3% to +17% | 2018: satellite sunlight was 7% above the plant's sensor. 2017: not explained |
| Social Circle, Georgia, fixed, 39 MW | 4 of 6 | −6% to +32% | Peak output fell from 32 to about 23 MW after late 2021, while sunlight matched the sensors within 5%. Looks like lost equipment |
| Cary, North Carolina, tracker, 1.3 MW | 1 of 1 | +9% | |
| Cary, North Carolina, tracker, 1.0 MW | 0 of 2 | +17% to +38% | One inverter ran well below its twin from mid-2022. 2021 is not explained |

## What we learned after the test

These came from looking at the results, so they are leads and not proof.

1. **The chain corrects the average, not the scatter.** Once the old flat factor's average is corrected, its typical rooftop error is 8.3%. The new chain's is 9.1% with dust and 8.3% without. Separate drivers explain *why* output is lost, but on rooftops they did not make single-roof predictions tighter.
2. **Each roof has its own fixed error.** Errors in year one and year two correlate at 0.85, and typically differ by only 2.4 points. Shade, a wrong size or a wrong tilt would all do this.
3. **Our dust model probably overstates dust in dry parts of the US.** In semi-arid climates (29 roofs), the middle error is −3% without modelled dust and −11% with it. Owners cleaning their panels would look the same.
4. **Dust is visible in real data.** At Arbuckle, output sags in most dry summers and recovers in winter.

## Limits

- All test plants are in the United States. Nothing here proves accuracy in Africa or the Gulf.
- Owners typed in rooftop size, tilt and direction. Twelve roofs listed as facing north produced far more than that allows, so some entries are wrong.
- Snow, trees and nearby buildings are not modelled.
- Hourly averages hide short peaks, so losses at the inverter limit are slightly understated.
- Two archive trackers were skipped: one failed the archive's quality check, and one stores its data as thousands of daily files.

## Rebuild every number

```bash
python scripts/fetch_plants.py DATA rooftops
```
```bash
python scripts/fetch_plants.py DATA metered
```
```bash
python scripts/validate_chain.py DATA test
```
```bash
python scripts/validate_chain.py DATA metered
```
```bash
python scripts/chain_summary.py DATA
```

This also needs `build/grid.npz` from `scripts/reproduce.sh`. Results per system are in [`data/chain_rooftops.csv`](../data/chain_rooftops.csv) and [`data/chain_metered.csv`](../data/chain_metered.csv).
