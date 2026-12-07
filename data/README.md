# Input data

`demo/` is a tiny **synthetic** three-month AOI. Generate it locally with `python scripts/create_demo_data.py` from the repository root to run the workflow without downloading external data. Its raster values and building geometries are artificial, not actual satellite imagery or urban-development evidence.

Put your real SpaceNet 7 sample AOI under `data/sample/`, or provide its actual path using `--aoi`. Do not commit the original SpaceNet 7 dataset to Git. See the root README for downloading, input naming and commands.

`UDM_masks/` is optional. When a comparison lacks a mask, the standard workflow still exports observed building counts and marks candidates with unknown observation quality as uncertain.

To map candidate additions using persistent IDs from `labels_match/`, run from the project root:

```powershell
python analyze_persistent_additions.py --aoi data/sample/L15-0506E-1204N_2027_3374_13
```

The script exports `outputs/persistent_new_candidates.geojson` with each candidate's footprint at first appearance. An ID must be absent from all earlier available labels, have a preceding calendar month of labels, and appear in its first month and the next two calendar months. At least four consecutive months of reference labels are required. These are candidate additions supported by repeated annotations.

The script also writes `monthly_label_quality.csv` alongside the GeoJSON. For each month, it finds the IDs shared by the previous and next calendar months and reports the fraction of those IDs missing from the middle month. Fractions at or above 10% are flagged as `suspect`. Use `--label-gap-threshold` to change the cutoff. The report marks months with a missing neighbor or no shared neighbor IDs as `not_assessable`. This check uses reference labels only and preserves the original building counts.

An ID present in both neighboring months is counted as present in the middle month, regardless of the quality threshold. The report records how many IDs were restored in `restored_building_count` and provides `corrected_building_count` and `corrected_growth_rate_pct` for trend plots. Corrected growth compares consecutive calendar months and is blank when the previous month is absent or has zero buildings.

When all comparison months have `labels_match` files, `run_spatial_analysis.py` uses the same ID history for both maps, the building and grid GeoJSON layers, and the monthly statistics. The analysis fills isolated one-month gaps using the previous footprint and uses three-month persistence to classify candidate additions and removals. Later reference months can supply evidence. With `analysis_method=reference_ids`, `new_count` and `removed_count` count candidates, and `unchanged_count` counts continued presence by ID regardless of footprint edits. The hotspot map colors cells by addition candidate count. If any comparison month lacks reference labels, the entire run uses geometry matching and optional UDM checks (`analysis_method=geometry_udm`).
