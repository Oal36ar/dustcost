# 2. The model: how dust lands, sticks and washes off

**Finding.** Published dust physics alone misses field readings by a factor of 7. The same equations, with their weak points learned from 43 readings, miss by a factor of 1.9 at places the model never saw. That is better than every pure machine learning method we tried on the same data, though only just ahead of a neural network.

![Predictions for places hidden from the model, and the same test for ten methods](readings.png)

## The idea

Physics gets the *shape* right: dust builds up day by day, blocks less and less extra light as it thickens, and leaves when it rains. It gets the *size* wrong, because satellites see dust in the air and not the dust that sticks to glass. So the equations keep the shape, and learning corrects the size.

## Step 1: dust lands

Each day, a thin layer settles on the panel:

`dust per day = (fine dust × 0.0009 m/s + coarse dust × 0.004 m/s) × one day × cos(tilt)`

Fine and coarse dust come from the Copernicus CAMS satellite and weather model. The speeds are the defaults of Coello and Boyle ([2019](https://doi.org/10.1109/JPHOTOV.2019.2919628)), as used in pvlib.

## Step 2: it builds up until something washes it

`dust today = dust yesterday + dust per day`, or zero after a wash or enough rain.

## Step 3: it blocks light

`light lost = cap × erf(0.17 × dust^0.8473 × 0.3437 ÷ cap)`

The published cap is 34%. Field readings go above 50%, so we let the data choose it.

## Step 4: learning fixes the size

`log(loss) = log(physics) + Gaussian process(climate) + noise`

The climate inputs are average dust, humidity, wind, the share of fine dust, and the number of rainy days. A Gaussian process is a smooth curve that is confident near data and unsure far from it. That second property is why we use it: the range widens by itself where there are no readings.

Everything is fitted together, with gradients passing through the physics (NUTS in NumPyro and JAX, 4 chains, 2,000 draws, worst r-hat 1.003).

| What was learned | Published value | Learned (80% range) |
|---|---|---|
| Rain in a day that washes a panel | 1 mm, our first assumption | 5 mm (3 to 9) |
| Most light that dust can block | 34% | 51% (38 to 76) |
| How dust on glass grows when dust in the air doubles | doubles | grows by about 1.4 times |
| The same dust at 25% humidity, against 45% | no effect | about a quarter of the loss (0.10 to 0.68) |

The program ships 120 of the 2,000 draws, to stay small. Their middle values differ slightly: 5.7 mm and 49%.

## Step 5: a correction for the United States

US readings came out about five times lower than the model said. Estimates there are multiplied by 0.20. Why is still unknown. [Chapter 3](3-dust-check.md) shows how it was found and what we tried.

## Step 6: your own readings

If you have daily kWh, the global estimate becomes a starting point. The program follows 800 possible dust histories and keeps the ones that explain your meter. [Chapter 4](4-own-data.md) has the details and the tests.

## Did learning earn its place?

Every method had to predict places, then whole regions, that were hidden from it. Each place counts equally.

| Method | New places | New regions |
|---|---|---|
| **Physics + Gaussian process (used)** | **×1.88** | **×1.87** |
| Neural network, 20 averaged | ×1.93 | ×2.22 |
| Physics + small neural network | ×2.15 | ×2.16 |
| Gradient boosting | ×2.15 | ×2.25 |
| Gaussian process alone | ×2.16 | ×2.70 |
| Physics + linear climate terms | ×2.21 | ×2.14 |
| Random forest | ×2.55 | ×2.66 |
| Linear regression | ×2.64 | ×2.79 |
| Always guess the average | ×2.98 | ×3.02 |
| Published physics, no learning | ×7.36 | ×7.36 |

- **29 places is small.** When we resample them, the winner beats the neural network 60% of the time on new places and 90% on new regions. Likely, not proven.
- **The winner was picked with this same test**, so its score is slightly flattering.
- **Why not a bigger neural network?** 43 readings cannot train one. The small one we put inside the physics did worse than the Gaussian process.

## Limits

- Most readings come from abstracts and search extracts, not full papers, and most coordinates are approximate.
- Weather is from 2023 to 2025, but many readings are older. We matched the season, not the year.
- Mud from light rain, bird droppings, and dew that glues dust down are not modelled.
- The model is mostly guessing in the humid tropics and the far north. The [map](../site/index.html) has a layer that shows where.

## Rebuild

`bash scripts/reproduce.sh DATA` downloads the inputs and rebuilds the model, this table and the map. Readings are in [`data/training.csv`](../data/training.csv), held-out predictions in [`data/results/held_out_readings.csv`](../data/results/held_out_readings.csv), and sources in [References](references.md).
