# UrbanChangePy

A reusable Python geospatial library for multi-temporal urban building change detection and spatial analysis.

UrbanChangePy matches **existing building footprint annotations** across time; it does not extract buildings from satellite imagery using machine learning. It produces building-level changes, fixed-grid urban indicators, temporal summaries and maps. Usable Data Masks (UDM) help identify changes for which observation quality is insufficient.

## Quick start (Python 3.10+)

Extract the complete project and open its root directory in VS Code. Either activate an existing environment or create one:

```bash
conda create -n urbanchangepy python=3.10
conda activate urbanchangepy
python -m pip install -e ".[dev]"
python -m pytest -v
```

Alternatively, use `python -m venv .venv` and activate it (PowerShell: `.\.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`). The dependencies are defined in `pyproject.toml`.

### Run the synthetic demo

```bash
python scripts/create_demo_data.py
python run_spatial_analysis.py --aoi data/demo --t1 2018-01 --t2 2018-03 --mode pair --output outputs_demo_pair
python run_spatial_analysis.py --aoi data/demo --t1 2018-01 --t2 2018-03 --mode series --output outputs_demo_series
```

The generated demo contains three months and has 3, 3 and 4 buildings respectively. Pair mode compares January directly to March. Series mode compares January–February and February–March. The raster pixels and footprints are synthetic.

## Real dataset: SpaceNet 7

The project uses the SpaceNet 7 Multi-Temporal Urban Development Dataset for development and evaluation. It expects monthly GeoTIFF satellite imagery, GeoJSON building footprints and optional single-band uint8 UDMs. Download the sample from the public S3 bucket using [AWS CLI](https://aws.amazon.com/cli/). Run from the project root (the `data/` directory already exists):

```bash
aws s3 cp s3://spacenet-dataset/spacenet/SN7_buildings/tarballs/SN7_buildings_train_sample.tar.gz data/ --no-sign-request
tar -xzf data/SN7_buildings_train_sample.tar.gz -C data/
```

Expected layout of one AOI (Area of Interest):

```text
data/sample/L15-0506E-1204N_2027_3374_13/
├── images/          global_monthly_YYYY_MM_mosaic_<AOI>.tif
├── labels/          global_monthly_YYYY_MM_mosaic_<AOI>_Buildings.geojson
├── UDM_masks/       global_monthly_YYYY_MM_mosaic_<AOI>_UDM.tif (optional)
├── labels_match/    reference IDs for evaluation (optional for analysis)
├── labels_match_pix/ (not used by analysis)
└── images_masked/    (not used by analysis)
```

Do not commit the original dataset to Git. If your data are extracted elsewhere, pass the path of the actual AOI folder containing `images/` and `labels/` using `--aoi`.

## Run real analysis

Directly compare two user-selected months:

```bash
python run_spatial_analysis.py --aoi "data/sample/L15-0506E-1204N_2027_3374_13" --t1 2018-01 --t2 2019-12 --mode pair --cell-size 100 --iou-threshold 0.5 --min-usable-fraction 0.8 --output outputs_pair
```

Analyze all adjacent monthly pairs within the specified range:

```bash
python run_spatial_analysis.py --aoi "data/sample/L15-0506E-1204N_2027_3374_13" --t1 2018-01 --t2 2019-12 --mode series --output outputs_series
```

Omit dates to run all available consecutive months in the AOI. With the default sample path, the following is sufficient:

```bash
python run_spatial_analysis.py
```

| Argument | Meaning | Default |
|---|---|---|
| `--aoi` | Path to one AOI folder | `data/sample/L15-0506E-1204N_2027_3374_13` |
| `--t1` | First observation, YYYY-MM | First available month in series mode |
| `--t2` | Last observation, YYYY-MM | Last available month in series mode |
| `--mode` | `pair` (endpoints) or `series` (adjacent pairs) | `series` |
| `--cell-size` | Grid size in metres | 100 |
| `--iou-threshold` | Minimum IoU for matching, in (0,1] | 0.5 |
| `--min-usable-fraction` | Minimum usable pixel fraction | 0.8 |
| `--output` | Output folder | `outputs` |

Both dates must be supplied together, and T1 must precede T2. Pair mode requires both dates and produces one comparison and two observation rows; series mode produces N−1 comparisons for N selected months. This version loads and validates the whole contiguous AOI before selecting periods, including in pair mode. A missing or invalid unrelated month can therefore prevent analysis. Use different output directories to retain results from different runs. `python run_spatial_analysis.py --help` displays the supported options.

## Workflow and team contributions

```text
User input (AOI, T1, T2, mode, thresholds, grid size)
  -> Person 1: Raster / vector loading, CRS, alignment and temporal validation
  -> Validated TemporalData objects
  -> Person 2: Spatial index, polygon IoU, greedy one-to-one matching
  -> Preliminary change classification and UDM quality assessment
  -> Building change GeoDataFrame
  -> Person 3: Restore original geometries, fixed grid, spatial join and intersection
  -> Grid aggregation, growth indicators and temporal summaries
  -> GeoJSON / CSV / PNG
```

| Module | Responsibility |
|---|---|
| `preprocessing/raster.py` | GeoTIFF and UDM loading, metadata, aligned usable pixel mask |
| `preprocessing/vector.py` | GeoJSON loading, geometry and ID checks |
| `preprocessing/validation.py` | CRS, reprojection, extent and metadata validation |
| `preprocessing/temporal.py` | Monthly TemporalData and validated series |
| `matching/building_matching.py` | IoU, spatial candidate search, greedy one-to-one assignment |
| `matching/change_detection.py` | Candidate change classification and complete pair analysis |
| `matching/observation.py` | UDM quality assessment |
| `matching/evaluation.py` | Reference-ID matching metrics |
| `analysis/grid.py` | Fixed metric grid generation, optional study-area clipping |
| `analysis/aggregation.py` | Original geometries, representative-point counts, polygon intersection and union |
| `analysis/statistics.py` | Growth rate, building density and coverage ratio |
| `analysis/temporal_analysis.py` | Ordered temporal summaries |
| `analysis/export.py` | GeoJSON, CSV and PNG export |
| `visualization/` | Change map, descriptive hotspot map and temporal charts |
| `run_spatial_analysis.py` | Unified command-line workflow |
| `evaluate_sample_matching.py` | Independent reference matching evaluation |

### Python API example

```python
from urbanchangepy.preprocessing.temporal import load_validated_temporal_series
from urbanchangepy.matching import analyze_building_changes
from urbanchangepy.analysis import attach_original_geometries

months = load_validated_temporal_series("data/demo")
try:
    by_period = {month.period: month for month in months}
    t1 = by_period["2018-01"]
    t2 = by_period["2018-03"]
    changes = analyze_building_changes(t1, t2)
    changes = attach_original_geometries(changes, t1, t2)
    print(changes[["period_t1", "period_t2", "change_type"]])
finally:
    for month in months:
        month.close()
```

The lower-level preprocessing API can load a single month via `load_temporal_data()`. It also supports `require_udm=True` for mandatory masks. A canonical `building_id` field is checked if present; repeated raw `Id=0` is treated as a placeholder. Specify `id_column` explicitly when meaningful IDs exist.

## Outputs

| File | Content |
|---|---|
| `building_changes.geojson` | Building-level change records for all selected pairs |
| `grid_statistics.geojson` | Fixed-grid spatial indicators for all selected pairs |
| `monthly_statistics.csv` | Observation counts, coverage, density and change indicators |
| `change_map.png` | Pair mode: building changes between the dates named in the title |
| `growth_hotspot_map.png` | Pair mode: growth concentration between the dates named in the title |
| `temporal_trend.png` | Pair mode: endpoint count comparison bars. Series mode: monthly count trend. Both label the first and last counts. |
| `monthly_change_candidates.png` | Series mode: monthly additions above zero and removals below zero, with hatching for suspected events |
| `quarterly_hotspot_maps.png` | Series mode: quarterly addition totals on a fixed grid with a shared color scale |

Series figures use the later month of each adjacent comparison. Quarterly panels sum additions across the selected comparison months and label quarters with fewer than three months. With reference IDs, additions and removals are persistence-supported candidates. Use separate output folders for pair and series runs.

GeoJSON uses EPSG:4326; area fields stay in m². Secondary geometries are stored as WKT attributes in EPSG:4326. `id_t1` / `id_t2` are zero-based row positions, not stable building IDs. Preserve the source footprint order during matching and geometry recovery.

Count each building once using its representative point. Split footprint areas across cells via polygon intersection, and use polygon union for observed coverage. The observed net change and quality-supported net change are different concepts; changes flagged uncertain are excluded from quality-supported event counts and area contributions. Coverage statistics include the observed footprint annotations. A zero baseline yields undefined growth, not infinite growth. First observation has no preceding changes. Pair mode growth covers the full interval, not a monthly rate; `interval_months` records its length. Maps in series mode visualize the last pair, while data tables include all comparisons.

## Matching evaluation (optional)

Evaluate geometry-only matches against the known reference IDs in `labels_match/`, separately from production analysis:

```bash
python evaluate_sample_matching.py --t1 2018-01 --t2 2018-02
```

For the included synthetic demo:

```bash
python evaluate_sample_matching.py --reference-dir data/demo/labels_match --aoi DEMO --t1 2018-01 --t2 2018-03
```

Outputs: TP, FP, FN, precision, recall and F1. The demo has two correct matches and no false positives or false negatives; this does not establish accuracy on real imagery or change classification accuracy.

## Testing

```bash
python -m pytest -v
```

The tests include corresponding module-level unit tests, synthetic file integration tests between Persons 1 and 2, the three-person pipeline, output export and time selection. Real sample preprocessing integration is skipped when the sample is absent. To use a nondefault local sample path in PowerShell:

```powershell
$env:URBANCHANGEPY_SPACENET_SAMPLE = "data/sample/L15-0506E-1204N_2027_3374_13"
python -m pytest tests/test_preprocessing_integration.py -v
```

This original test assumes the 24-month 2018–2019 sample. See `docs/VERIFICATION.md` for the integrated package's actual verification results.

## Limitations

- Footprint annotations are required; the library does not automatically detect buildings from raw imagery.
- The current matching is greedy and one-to-one, not globally optimal; split/merge and major footprint shifts can be misclassified.
- Missing masks, low usable fraction, no selected pixels or insufficient mask coverage result in uncertain candidate changes. Good UDM quality does not prove a real demolition or construction.
- Inputs must follow the SpaceNet 7 file naming and grid alignment assumptions. The inherited preprocessing overlap check rejects entirely empty monthly footprint layers.
- The hotspot visualization is descriptive, not a statistical significance test. Thresholds are initial project design choices and should be validated using real data.
- Source package is integrated and synthetic tests were run; real SpaceNet 7 data are not included and full real-data performance is not yet verified here.

## Coding standards and contribution

1. Use `snake_case` for functions/variables, `PascalCase` for classes, `UPPER_CASE` for constants.
2. Add type hints for arguments and returns where practical.
3. Use English docstrings that describe the purpose, inputs and outputs of each function.
4. Use English comments for complex algorithms and key operations.
5. Keep functions focused and avoid duplicate code; reuse the earlier modules.
6. Validate paths, input types and geometries; raise appropriate errors.
7. Write corresponding unit tests for normal and exceptional cases; run integration tests.
8. Follow PEP 8 and consistent formatting.
9. Keep public interfaces backward compatible: preserve names, parameters, defaults, types, return schemas, CRS/units, row positions and behavior. Discuss breaking changes with downstream members before merging. Work on a dedicated branch and use pull requests after running the whole test suite.

The historical Person 2 and Person 3 notes are in `docs/`; this root README supersedes any older CLI examples. The upstream repository is https://github.com/yipeng-913/UrbanChangePy.
