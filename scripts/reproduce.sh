#!/usr/bin/env bash
# Download inputs, benchmark every model, train, map the world, rebuild the page data.  usage: scripts/reproduce.sh DATA_DIR
set -euo pipefail; D=$1; mkdir -p build; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/fetch_global.py "$D"
python scripts/features.py "$D" build/features.npz
for by in place region; do for m in mean ridge forest boosting gp neural_net raw one_rate old hybrid hybrid_nn hybrid_gp; do echo "$m $by"; done; done |
  xargs -P4 -L1 sh -c 'python scripts/learn.py build/features.npz "build/bench_$1_$0.json" "$0" "$1"'
python scripts/train.py build/features.npz
python scripts/build_grid.py "$D" build && cp build/grid.json site/
FROM=2026-01-01 TO=2026-10-01 python scripts/fetch_global.py "$D/2026" pm10 pm2_5
python scripts/build_tiles.py "$D" site      # weather files for the page's own-file check
python scripts/where_next.py build/grid.npz site/cities.json build/next.json
python scripts/build_evidence.py build site/evidence.json
# Where the US correction (dustcost/learned.py, US_FACTOR) comes from
python scripts/removal_features.py "$D" build/removal_us.npz data/training_us.csv
python scripts/us_correction.py build/removal_us.npz
