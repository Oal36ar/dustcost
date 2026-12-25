# 7. Evidence and limits

The main tests, passed or failed, in one place. Pass marks marked "before" were written down before looking at the results.

## Scoreboard

| Question | Data | Pass mark | Result | |
|---|---|---|---|---|
| Does the yield chain predict real output? | 282 US roofs, never seen | Middle error within 10%, before | −0.9% | **Pass** |
| The same, metered plants | 5 US plants, 24 plant-years | Every year within 10%, before | 18 of 24 | **Fail** |
| Does the dust model work at new places? | 43 readings, each place hidden in turn | None set | ×1.88 typical error; range held 82% | Best of 12 versions tested |
| Does it match dry US roofs? | 148 roofs, 618 rain events | Rules set before, no pass mark | 8.0% modelled, 2.0% measured | **Fail**, then corrected |
| After the US correction | The same roofs | None: they had revealed the problem | 1.4% modelled, 2.0% measured | Better, not a blind test |
| Can it find a known loss in an owner's file? | 145 cases on US roofs | Miss of 1.5 points or less, range 75 to 85%, before | 1.5 points, 83% | **Pass**, just |
| The same with faulty weather records | 145 cases | The same | 1.5 points, 79% | **Pass**, just |
| Does it see dust at a real plant? | Arbuckle, California | Agrees with RdTools within its range, before | 2.4% against 7.6%; ranges overlap | **Partly** |
| Does it match recovery after rain on dry roofs? | 54 US roofs, 118 rains | None; the model had seen these readings | +2.1% fitted against +3.0%; +5.2% against +6.6% | Reads low |
| Is a lost kWh priced correctly? | 160 real customers, free export | Middle error of 10% or less, before | 2.6 to 4.4% | **Pass** |
| The same, export limited to a third | The same customers | The same | 6.8% with self-use known, 13.9% without | **Pass / fail** |
| The same, no export allowed | The same customers | The same | 23.5% | **Fail** |
| Does the web page match? | 134 known-answer cases | 2.0 points or less, range 75 to 85%, before | 1.4 points, 81% | **Pass** |
| Does the page price a lost kWh like the command line? | 12 cities, 5 tariffs | Within 5%, before | 0.8% middle, 4.0% worst | **Pass** |

Details: [yield chain](1-yield-drivers.md), [model](2-the-model.md), [US check](3-dust-check.md), [own data](4-own-data.md), [money](5-value-of-a-kwh.md), [page](6-the-page.md).

## Limits

Read these before using a number from this project.

1. **No plant from Africa or the Gulf has been tested.** Every real system in our tests is American. The model learned from published readings in Africa and the Gulf, but that is not the same as checking it on a plant there.
2. **29 places teach the global model.** Where readings are far away, the range is wide for a reason.
3. **It may read too high in places with modest dust.** That was true in the US, and we do not know why. Much of Europe and Australia could be the same.
4. **It may read too low when dust is very heavy.** With an owner's data it leans 1.5 points low on average, and more on systems that are never washed.
5. **Daily data hides small losses.** Haze, faults and clouds look a little like dust. Below about 2% loss, do not expect a clear answer.
6. **The known-answer tests flatter us.** The dust we added follows the same kind of physics the model assumes.
7. **Planned but not done:** a test against the NREL soiling map (255 US locations, which we could not obtain) and a comparison with Solar Data Tools.

**Use it to** screen sites, plan washing, and decide whether a proper measurement is worth paying for. **Do not use it to** settle a contract or a warranty claim.

## Mistakes we found and fixed

| When | What was wrong | What changed |
|---|---|---|
| Dust check | Dry US estimates were several times too high | US correction, and a warning for similar places |
| Own data | The first version assumed one dust rate for the whole record, and missed a dusty summer at Arbuckle | The rate can now change; that plant is no longer an untouched test |
| Writing these docs | RdTools' low estimate was read as its middle one, making it look worse (5.1 points and 29%) | Corrected to 4.2 points and 52%. A test now recomputes the main figures from [`data/results/`](../data/results) |

## Can it be rebuilt?

On 25 December 2026 we ran `scripts/reproduce.sh` in an empty folder, on the same computer used to build the project (4 processors, 16 GB of memory).

| Part | Rebuilt against published |
|---|---|
| 24 benchmark scores | Largest gap 0.02, in a fit that uses random sampling |
| Trained model | Same middle values |
| World map, 97,241 cells | Identical |
| 273 weather files for the page | Identical |
| US correction | 0.20, the same |

This covers the global model, the map and the page's weather. The tests in chapters 1 and 3 to 6 have their own commands and were not rerun that day.

## What would help most

One plant in the Gulf or Africa: three months or more of daily kWh, with the dates it was washed. See [how to contribute](../CONTRIBUTING.md).
