# 3. Is the dust model right? A check with 292 real roofs

**Finding.** In dry parts of the United States the dust model predicts too much loss: roughly 2 to 4 times too much on roofs, and about 5 times against direct US measurements. A US correction now fixes the size of the error (see [The fix](#the-fix)). The tables before that section describe the model *before* the fix.

This is **Tier 2** evidence: dust loss inferred from electricity. It is kept apart from **Tier 1**, the 43 field readings from 29 places that the model learned from.

## The test

Rain washes panels. After a long dry spell, output should jump by the amount of dust that was there. We compared that jump with the model's, using clear days in the 10 days before and after rain. The rules were fixed before looking at results. Ranges are 90%, resampled by 1° area.

| Dry climates | Events | Measured jump | Modelled jump |
|---|---|---|---|
| Real rain after 14+ dry days | 618 | +2.0% (1.1 to 3.6) | +8.0% |
| Control: fake rain date inside a dry spell | 275 | −1.7% (−3.3 to −0.4) | −1.0% |
| Control: modelled dust added to real data | 615 | +9.3% (7.2 to 12.6) | +7.3% extra |
| Only after 60+ dry days | 125 | +5.8% | +18.2% |

The second control shows that dust as large as the model claims would have been seen.

**Per dry day, after 60+ dry days: 0.049% measured, 0.144% modelled.** An independent study of 186 California sites reports an average of [0.051% a day](https://escholarship.org/content/qt5kd297nm/qt5kd297nm_noSplash_6bccef5cbbf6209440ec3a902cfafc74.pdf) (Mejia and Kleissl).

## Why it happens

We do not know yet. One suspect is the learned correction, which multiplies dust by 6.7 at the typical dry US roof, against 2.7 at a typical training place. Few training places have so little dust. That cannot be the whole story, because the error grows with satellite dust:

| Satellite dust (g/m² a day) | Events | Measured jump | Modelled jump |
|---|---|---|---|
| Up to 0.0028 | 302 | +1.9% | +6.0% |
| 0.0028 to 0.004 | 254 | +2.1% | +8.5% |
| Above 0.004 | 62 | +2.2% | +15.3% |

Measured loss barely changes while modelled loss more than doubles. So satellite dust may say little about differences between dry US roofs, or wind may remove dust, which the physics leaves out.

A missing limit on dust loss is not the cause: the model already has one, at about 51%. Owners who clean their panels, and light rain, could explain part of the gap.

## The standard method did not work on this data

RdTools' stochastic rate and recovery method gave a 7.5% loss on dry-climate roofs and 7.2% on wet-climate roofs, where the model expects about 1%. Adding known dust averaging about 6% moved its answer by only 2 points. With daily readings and satellite sunlight, it mostly measures noise. It may work well with on-site light sensors, which is what it was built for.

## Limits

- In wet climates output *fell* 1.8% after rain, so rain changes more than dust. Allowing for that, the measured jump is about 63% of the modelled one (35 to 97%). The size of the error is therefore uncertain, and this strictest comparison only just rules out no error.
- Satellite dust data starts in 2022, so earlier years use average dust for each day of the year with that year's real rain.
- This says nothing directly about dusty regions such as the Gulf or the Sahel, where most training readings come from.

## The fix

Estimates in the 48 contiguous states are now multiplied by **0.20**, with a wider range. The effect fades to nothing 500 km outside the border, which is an assumption. The rest of the world is unchanged.

The factor comes from US readings the model never trained on, not from the roofs:

| US source | Global model | Measured | Ratio |
|---|---|---|---|
| [20 soiling stations](https://doi.org/10.1002/pip.2860), clean cell beside a dirty one | 6.9% | about 1.4% | 0.20 |
| 186 California sites (Mejia and Kleissl), over 14 dry days | 3.5% | 0.7% | 0.20 |
| Phoenix, Arizona State University thesis, over 14 dry days | 4.2% | 0.85% | 0.20 |

**These agree more closely than the data deserve, so part of that is luck.**
- The station paper plots its losses without naming the stations, so we read the middle value (0.95%) off its Figure 2 and compared it with the 20 counties as a group. We added 0.4 points because it says noon readings understate loss by up to 1 point. Adding 0 or 1 instead moves the factor to 0.18 or 0.23.
- We used county centres and seven cities in place of exact sites.
- We read the California figure in its abstract and the Phoenix figure in a search extract, not in the full papers.
- One paper cites 0.3% a day for a tracker in the "Southwest U.S." without a location. That is far above these three, and we could not use it.

### Did it work? The 292 roofs

| Dry-climate roofs | Measured | Before | After |
|---|---|---|---|
| Jump after rain, 618 events | +2.0% (1.1 to 3.6) | +8.0% | +1.4% |
| Jump after 60+ dry days | +5.8% | +18.2% | +3.3% |
| Loss per dry day, after 60+ dry days | 0.049% | 0.144% | 0.026% |
| Slope of measured on modelled (1 is ideal) | | 0.03 (−0.05 to 0.23) | 0.67 (−0.01 to 1.34) |

The average is now right within its range. **After long dry spells the model now reads about half of what the roofs show**, and it still says little about which US roof is dirtier. The roofs were never used to set the factor, but they did reveal the problem, so this is not a blind test.

### What we tried first, and rejected

The rule was set before the runs: best score on unseen places, and no worse than 1.88x typical error on the original 29. The two "nearby" versions and the final US factor were thought of after seeing earlier results.

| Change | Error on the 29 places | 20 US stations (measured about 1.4%) |
|---|---|---|
| None (this comparison's own fit) | 1.89x | 8.8% |
| Steady dust removal by wind and gravity | 1.87x | 8.6% |
| Removal that grows with wind | 1.88x | 8.5% |
| US readings added to training | 1.95x | 9.6% |
| US readings, plus an effect shared by neighbours | 2.09x | 7.6% |
| Global model, plus a correction from nearby readings | 2.05x | 4.8% |
| **Global model, plus one US factor** | **1.89x, unchanged** | **1.4%** |

Every US figure is for a source hidden from that version. Wind removal barely helped: the model learned to shed only 0.3% of the dust a day.

### What we still do not know

**Why** the US is cleaner than its weather suggests. One possibility is that studies elsewhere are published mostly where dust is a problem. If so, estimates for other places with modest dust and no readings, such as much of Europe or Australia, may be too high as well. The tool warns about that.

## Rebuild

```bash
python scripts/tier2_prepare.py DATA_DIR
```
```bash
python scripts/tier2_dust.py events DATA_DIR/pvdaq/rooftops.csv
```
```bash
python scripts/tier2_dust.py srr DATA_DIR/pvdaq/rooftops.csv
```
```bash
python scripts/tier2_dust.py events DATA_DIR/pvdaq/rooftops.csv us
```
```bash
python scripts/removal_features.py DATA_DIR build/removal_us.npz data/training_us.csv
```
```bash
python scripts/us_correction.py build/removal_us.npz
```
