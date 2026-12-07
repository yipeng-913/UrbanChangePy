# Person 3 — Spatial Analysis and Visualization

## Integration prerequisites

Merge or apply Person 1's original preprocessing modules and the previously
provided four-module Person 2 version before running the complete workflow.
The current GitHub `building-matching` snapshot (62c78af) does not expose
`analyze_building_changes`. Do not overwrite Person 1 or Person 2 source files
with this package. The existing Person 3 `grid.py` (8907e117) is extended while
retaining its original positional signature and default full-square grid.

Copy `src/urbanchangepy/analysis/`, `src/urbanchangepy/visualization/`, the tests
and `run_spatial_analysis.py` into the repository. Merge files if they already
exist. Keep all existing tests; the provided `test_grid.py` includes the old
normal-grid and invalid-cell-size scenarios. Add `matplotlib`, `pandas` and
`pyproj` to the existing `pyproject.toml` dependencies if missing; do not
replace other settings. Keep `outputs/` in `.gitignore` if outputs should not
be committed. Append this README section to the project's README as needed.

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
python run_spatial_analysis.py --cell-size 100
python run_spatial_analysis.py --cell-size 50 --output outputs_50m
```

The default AOI is `data/sample/L15-0506E-1204N_2027_3374_13` and the default
IoU threshold is 0.5. Pass `--aoi` to select another AOI and `--iou-threshold`
to change the matching threshold. The pipeline uses all available contiguous
months; the 24-month sample produces 23 pair comparisons and 24 stock rows.

## Public API and upstream reuse

```python
from urbanchangepy.analysis import (
    create_grid, attach_original_geometries, aggregate_changes,
    calculate_monthly_statistics,
)
from urbanchangepy.visualization import (
    plot_change_map, plot_hotspot_map, plot_temporal_trend,
)
from urbanchangepy.analysis.export import export_results
```

Person 1 is reused via `load_validated_temporal_series`, `TemporalData`,
`reproject_vector` and `close`. Person 2 is reused via
`analyze_building_changes(t1, t2, target_crs=...)`. Its `id_t1` and `id_t2` are
nullable positional indices into the original monthly footprint layers, not
persistent IDs. The adapter checks complete, unique positions and matching
periods, then reconstructs `geometry_t1` and `geometry_t2` without modifying
upstream code. Original row order must be retained. Do not feed filtered or
reordered monthly source layers to this adapter. Input IDs must be integer
positions, not floating-point numbers loaded from an arbitrary file. The
adapter retains existing fields (`area_t1_m2`, `area_t2_m2`, `area_change_m2`,
`quality_status`, etc.) rather than renaming them to the initial proposal.
It is designed for the four-module version, not the older January/February
schema. It is not a persistent building tracker.

## Spatial analysis rules

One fixed UTM CRS and one fixed grid are used throughout the AOI. The runner
projects the common raster footprint into UTM using its four corner points;
this approximates curved projected boundaries. Edge cells are clipped to that
study polygon. Grid areas are measured in m². No changing monthly building
bounds are used to define the grid. `create_grid` without `study_area` retains
the original full-square behavior, including possible edge extension.

Counts are assigned by `representative_point()` (inside the footprint), with
smallest `grid_id` resolving shared boundaries. Each monthly footprint counts
at most once; footprints whose representative point is outside the study area
are not counted, though their overlapping coverage is included. Each event
uses its T2 footprint, or T1 for removed/absent T2. Movement across a cell
boundary can change observed stock without a new/removed event in that cell.
Areas are computed by intersecting the original T1/T2 polygons with each cell.
The coverage numerator is the union of clipped polygons, avoiding overlapping
footprint double-counting. Cell area is the actual clipped area. Uncertain
records are retained in observed annotation stock but are excluded from
quality-supported event balance. Unchanged matches are not UDM-checked by
Person 2 and are excluded from the quality-supported area delta.

| Field | Meaning |
|---|---|
| `building_count_t1`, `building_count_t2` | Observed annotation stock |
| `new_count`, `removed_count`, `modified_count`, `unchanged_count`, `uncertain_count` | Event category counts (one cell per record) |
| `net_change` | Quality-supported new minus removed events |
| `observed_net_change` | Observed stock T2 minus T1 |
| `growth_rate_pct` | Observed stock percentage change, NaN if T1 is zero |
| `density_t1_km2`, `density_t2_km2` | Observed buildings per km² |
| `coverage_area_t1_m2`, `coverage_area_t2_m2` | Union footprint area within cell |
| `coverage_ratio_t1_pct`, `coverage_ratio_t2_pct` | Union footprint area / cell area × 100 |
| `area_change_m2` | Sum of signed clipped footprint area differences for supported new/removed/modified events only; not a coverage-union difference or a complete estimate of true change |
| `observed_area_change_m2` | Observed union coverage T2 minus T1 |
| `uncertain_intersection_count` | Number of uncertain records intersecting the cell; may occur in multiple cells, do not sum as unique events |

A zero quality-supported delta only means no net supported contribution; it
does not establish zero real change. Consult `uncertain_count` and
`uncertain_intersection_count`. A high UDM usable fraction does not prove a
real construction or demolition. Growth is based on observed annotations, not
an estimate corrected for missing observations. In the first month of monthly
statistics, preceding-event fields and growth are undefined (NaN). Monthly
counts and areas are recomputed by summing fixed-grid counts and union areas,
not averaging per-cell rates. All time intervals must be consecutive.

## Outputs

```
outputs/
  building_changes.geojson
  grid_statistics.geojson
  monthly_statistics.csv
  change_map.png
  growth_hotspot_map.png
  temporal_trend.png
```

GeoJSON contains all intervals and uses EPSG:4326 for interoperability;
metric attributes remain in m² or m as originally calculated. GeoJSON has one
active geometry, so original T1/T2 geometries are exported as additional
`geometry_t1_wkt` and `geometry_t2_wkt` properties in EPSG:4326. Keep the
in-memory GeoDataFrame for analysis or decode the WKT and project again before
using it for geometry operations. The two maps use the final interval, and
the time chart uses the full period. `plot_hotspot_map` defaults to new-event
counts: this is a descriptive concentration map, not a significance test
such as Getis-Ord Gi*. Other grid metrics can be selected explicitly.

## Tests and verification

- Eight unit-test files correspond to the eight implementation modules.
- `test_spatial_analysis_integration.py` runs against actual upstream modules
  when installed. It creates two synthetic monthly rasters and GeoJSON files
  following the original loader's file conventions.
- Local check: 15 passed, 1 skipped (upstream modules not installed in the
  test environment). The six output formats were exercised on synthetic data.
- No real SpaceNet 7 run, upstream integration run, or remote changes have
  been performed. Run all tests after combining the three modules; the
  integration test must pass, not skip, before considering the work integrated.
