## Building matching and change detection

Part 2 extends the existing monthly preprocessing API with geometry-based
building matching, preliminary change classification, UDM-based observation
quality checks, and reference-ID evaluation. It does not modify any module
under `urbanchangepy.preprocessing`.

### Module responsibilities

- `matching/building_matching.py`: polygon IoU, spatial-index candidate search,
  deterministic greedy one-to-one matching, and input validation.
- `matching/change_detection.py`: preliminary classification and the public
  `analyze_building_changes()` interface for two `TemporalData` objects.
- `matching/observation.py`: usable-pixel fractions and quality-aware
  classification, using the existing UDM decoder.
- `matching/evaluation.py`: pair-level TP, FP, FN, precision, recall and F1.
- `evaluate_sample_matching.py`: command-line evaluation using reference labels.

Comments marked `PERSON 1 REUSE` identify direct calls to preprocessing
functions. `PERSON 1 INTERFACE` identifies code that preserves the existing
input/output contracts. `PERSON 2` identifies new processing logic.

### Installation and tests

From the repository root, install the package and development dependencies:

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
```

The five new test files create synthetic vector and raster data without an
external dataset. `test_matching_pipeline.py` invokes the actual installed
preprocessing loader and then the new public change-detection interface.
The original preprocessing tests should be retained. The source bundle is an
overlay for the existing repository, not a standalone distribution. The
provided `pyproject.toml` preserves the inspected main branch configuration
and adds explicit `pyproj` and `pandas` dependencies.

### Compare two months

```python
from pathlib import Path

from urbanchangepy.preprocessing.temporal import (
    load_validated_temporal_series,
)
from urbanchangepy.matching import analyze_building_changes

root = Path("data/sample/L15-0506E-1204N_2027_3374_13")
months = load_validated_temporal_series(root)
try:
    changes = analyze_building_changes(months[0], months[1])
    print(changes["change_type"].value_counts())
    changes.to_file("data/changes.gpkg", layer="changes", driver="GPKG")
finally:
    for month in months:
        month.close()
```

Use a common fixed metric CRS when comparing a longer series; the default
estimates UTM from the earlier footprint layer. The API accepts non-adjacent
months and validates that T1 precedes T2. It borrows open readers from the
caller and never closes them. The current Part 1 validator rejects monthly
layers without any footprints; the low-level vector matching functions can
handle empty layers, but the full pipeline inherits this restriction.

### Matching and observation assumptions

The default matching threshold is 0.50 IoU. Matched footprints are provisionally
unchanged when IoU is at least 0.95 and relative area difference is at most
0.05; otherwise they are modified. Unmatched footprints are new or removed
candidates. A threshold of 0.80 usable pixels in both UDMs is required for
new, removed and modified candidates. All thresholds are configurable and are
initial design choices, not validated dataset-specific optimal values.

The UDM implementation reuses `usable_pixel_mask()` from preprocessing,
which supports a single-band uint8 mask where zero is usable. The same region
is checked in both months: the present polygon for unmatched footprints and
the union of both polygons for modified pairs. The code counts pixel centres
inside the region; it is not exact area-weighted coverage. Missing UDMs,
partial raster coverage, no selected pixel centres, or insufficient usable
fraction produce `uncertain`. Unchanged matches retain their annotation-based
classification without a UDM check (`quality_status=not_checked`). A good UDM
supports observation quality; it does not prove that an annotation change is
a physical construction or demolition. Greedy one-to-one matching does not
resolve split/merge events or guarantee a globally optimal assignment.

### Output contract for spatial analysis

| Field | Meaning |
| --- | --- |
| `id_t1`, `id_t2` | Nullable zero-based row positions in the corresponding monthly footprint table, not persistent IDs |
| `period_t1`, `period_t2` | Normalized YYYY-MM periods from TemporalData |
| `candidate_type` | Preliminary classification: unchanged, modified, new, removed |
| `change_type` | Final classification, including uncertain |
| `iou` | Pair IoU; missing for unmatched rows |
| `area_t1_m2`, `area_t2_m2` | Footprint areas in the common metric CRS; unobserved absence is NaN if uncertain |
| `area_change_m2` | T2 minus T1; NaN for uncertain changes |
| `usable_fraction_t1`, `usable_fraction_t2` | Usable pixel fractions or missing values |
| `quality_status` | adequate, low, unknown, not_checked |
| `geometry` | T2 footprint if present, otherwise T1 footprint |

Keep the original T1/T2 geometries available for per-grid area intersection.
The active output geometry alone cannot reconstruct both footprint areas in
each grid cell. Do not treat unknown area changes as zero or aggregate them
as confirmed changes. `unchanged` may include small nonzero measured area
differences within tolerance. The `new` and `removed` labels are inferred
from annotations and UDM quality, not independently confirmed real events.

### Reference evaluation

```bash
python evaluate_sample_matching.py
```

By default, the script reads January and February 2018 files from the sample
AOI's `labels_match/` directory. Run `python evaluate_sample_matching.py --help`
for other periods, AOIs or reference directories. The existing GeoJSON loader
and ID validator are reused. The matcher sees only geometry; the `Id` values
are used afterwards to score predictions. Do not pass the raw `labels/` field
`Id=0` to the reference evaluator. Precision, recall and F1 evaluate matching
pairs, not change classification accuracy. Undefined ratios are reported as
`None`.
