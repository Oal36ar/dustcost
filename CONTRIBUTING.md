# Contributing

## Share a measurement

This helps most. Any of these is useful:

| What you have | What to send |
|---|---|
| A plant with a meter | Daily kWh for 3 months or more, the dates it was washed, size in kW, tilt, and the nearest town |
| A clean panel beside a dirty one | Percent lost, days since the last wash, dates, tilt, and the nearest town |
| A paper or report | The link, and the page with the number |

**Before you share plant data, make sure you are allowed to.** The nearest town is enough; do not send an exact address or an owner's name.

The places that would teach the model most are Matadi, Bengkulu, Joinville, Mérida, Auckland, Perth, Manado and Addis Ababa (`scripts/where_next.py` ranks them). Namibia, Botswana, Ghana and Nigeria have no usable reading yet.

To add a reading yourself, add a row to [`data/training.csv`](data/training.csv):

| Column | Meaning |
|---|---|
| `place`, `lat`, `lon` | Name and coordinates |
| `start_month`, `end_month` | Season of the reading, 1 to 12 |
| `days` | Days without washing |
| `kind` | `dry`: loss after that many days without rain. `end`: loss on the last day, rain included. `mean`: average loss over the period |
| `tilt` | Degrees from flat, or empty |
| `loss_pct` | Percent lost |
| `quality` | 1 if clearly stated, 2 if something was assumed |
| `source` | DOI or link |

## Change the code

```bash
pip install -e ".[dev,train]" && pytest
```

- If you change a model, rerun its test in `docs/` and update the numbers, better or worse.
- Set the pass mark before you look at the result, and report failures.
- Headline numbers in the docs are recomputed from `data/results/` by `tests/test_results.py`.
- In figures, brown is the model and blue is a measurement.
