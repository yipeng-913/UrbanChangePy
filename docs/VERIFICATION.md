# Integrated package verification

## Provenance

- Person 1: four preprocessing modules, empty package initializers and all five original test files recovered from GitHub `main` commit `03aa1a5bb69d5b1377f07033e261c290dc400e8e`. Git blob hashes checked against the repository tree; the four modules and five tests match exactly.
- Person 2: supplied `UrbanChangePy_Part2_final` four-module version and corresponding tests and evaluation script.
- Person 3: supplied `UrbanChangePy_Part3` source and tests; restored the shared `tests/conftest.py` from its original ZIP.
- Time input: supplied `UrbanChangePy_TimeInput.zip` overrides the runner and temporal analysis module and adds the time selection tests.
- Integration packaging: added Matplotlib to dependencies, consolidated README, ignored real data and generated outputs, supplied synthetic three-month demo data and its reproducible generator and example outputs. No remote repository changes were made.

## Executed checks

Editable install (`python -m pip install -e . --no-deps --no-build-isolation`) succeeded using the installed dependencies.

`python -m pytest -q`: **82 passed, 1 skipped, 2 warnings**. The skipped case is the original real SpaceNet 7 sample preprocessing test, since that dataset was not available. Both synthetic upstream integration tests ran successfully. The two warnings are NumPy scalar conversion deprecation warnings emitted by pyproj during the original CRS test; there were no test failures.

CLI smoke tests on the included synthetic dataset:

- Pair mode, January to March 2018: 1 comparison, 2 observation rows, 5 building-change records, 6 files exported.
- Series mode, January to March 2018: 2 comparisons, 3 observation rows, 8 building-change records, 6 files exported.
- Synthetic matching evaluation, January to March: TP=2, FP=0, FN=0, precision=recall=F1=1. These are toy-data metrics, not real-world accuracy.

Test environment: Python 3.13.5, NumPy 2.3.5, Rasterio 1.5.0, GeoPandas 1.1.2, Shapely 2.1.2, pyproj 3.7.2, pandas 2.2.3, Matplotlib 3.10.8, pytest 9.0.2. The declared Python minimum remains 3.10; other environments were not exercised here.

Real SpaceNet 7 data acquisition and full pipeline execution remain to be verified locally. See README for the real-data commands and limitations.
