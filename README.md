# UrbanChangePy
**A Python geospatial library for multi-temporal urban building change detection and spatial analysis.**

## Dataset
The project uses the SpaceNet 7 – Multi-Temporal Urban Development Dataset for development and testing.The dataset provides monthly satellite imagery and corresponding building footprint annotations.The current development uses the SpaceNet 7 data, including:
- GeoTIFF satellite imagery
- Building footprint annotations in GeoJSON format, with building IDs for multi-temporal matching
- Usable Data Masks (UDM)

## Dataset Download

UrbanChangePy uses the **SpaceNet 7 – Multi-Temporal Urban Development Dataset**.

The sample dataset can be downloaded from the public SpaceNet 7 AWS S3 bucket.

### 1. Install AWS CLI

Install [AWS CLI](https://aws.amazon.com/cli/) if it is not already available.

### 2. Download the sample dataset

Run the following commands from the project root directory:

```bash
mkdir -p data

aws s3 cp s3://spacenet-dataset/spacenet/SN7_buildings/tarballs/SN7_buildings_train_sample.tar.gz data/ --no-sign-request
```

### 3. Extract the dataset

```bash
tar -xzf data/SN7_buildings_train_sample.tar.gz -C data/
```

### 4. Dataset structure

The extracted sample contains:

- `images/` – Satellite imagery
- `images_masked/` – Masked satellite imagery
- `labels/` – Building annotations
- `labels_match/` – Matched building annotations
- `labels_match_pix/` – Pixel-coordinate building annotations
- `UDM_masks/` – Usable Data Masks

**Note:** The dataset is stored locally in the `data/` directory. Do not upload the original dataset to the repository.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/yipeng-913/geospatial-processing-project.git
cd UrbanChangePy
```

### 2. Create and activate a Conda environment

```bash
conda create -n urbanchangepy python=3.10
conda activate urbanchangepy
```

### 3. Install the project and its dependencies

```bash
python -m pip install -e ".[dev]"
```

This command installs UrbanChangePy, its required dependencies, and the development dependencies (including pytest).

### 4. Run the tests

```bash
python -m pytest
```

**Note:** The project dependencies are defined in `pyproject.toml`. There is no need to install them individually.

## Monthly preprocessing workflow

Place one AOI's monthly files in the following directory layout. UDM files are
optional because some SpaceNet 7 months do not have a mask.

```text
<aoi-directory>/
├── images/
│   └── global_monthly_YYYY_MM_mosaic_<AOI>.tif
├── labels/
│   └── global_monthly_YYYY_MM_mosaic_<AOI>_Buildings.geojson
└── UDM_masks/
    └── global_monthly_YYYY_MM_mosaic_<AOI>_UDM.tif
```

Load and validate all months in an AOI directory:

```python
from pathlib import Path

from urbanchangepy.preprocessing.raster import (
    inspect_udm,
    usable_pixel_mask,
)
from urbanchangepy.preprocessing.temporal import (
    load_validated_temporal_series,
)

aoi_directory = Path("data/sample/L15-0506E-1204N_2027_3374_13")
months = load_validated_temporal_series(aoi_directory)
try:
    for month in months:
        print(month.period, len(month.footprints), month.image.crs)
        if month.udm is not None:
            print(inspect_udm(month.udm).unique_values_by_band)
            usable = usable_pixel_mask(month.udm)
            print("usable pixels:", int(usable.sum()))
finally:
    for month in months:
        month.close()
```

The loader checks monthly continuity, raster metadata, vector geometry, CRS,
spatial overlap, and UDM alignment. UDM coverage may be made mandatory with
`require_udm=True`. A canonical `building_id` property is checked when present;
the raw sample's repeated `Id=0` property is treated as a placeholder, not a
building identifier. Supply `id_column` when your annotation files use a
different, meaningful ID field.

The SpaceNet 7 integration test uses the sample AOI under `data/sample` when it
is available. Set `URBANCHANGEPY_SPACENET_SAMPLE` to another AOI directory to
run that test against a different local sample.

## 代码规范（Coding Standards）

为了保证项目代码的一致性、可读性和可维护性，所有组员应遵守以下规范：

1. **命名规范**
   - 函数名和变量名使用小写字母及下划线（`snake_case`）。
   - 类名使用大驼峰命名（`PascalCase`）。
   - 常量使用大写字母及下划线（`UPPER_CASE`）。

2. **类型声明（Type Hints）**
   - 函数参数和返回值应尽量声明数据类型。
   - 例如：`def load_data(path: str) -> GeoDataFrame:`

3. **文档字符串（Docstrings）**
   - 每个函数都应包含 Docstring。
   - 简要说明函数的用途、输入参数和返回值。
   - 统一使用英语编写。

4. **代码注释（Comments）**
   - 复杂算法和关键操作应添加注释。
   - 注释统一使用英语，说明代码的目的和逻辑。

5. **函数设计**
   - 每个函数尽量只负责一项明确的任务。
   - 避免重复代码，提高代码复用性。

6. **错误处理**
   - 对文件路径、输入数据和几何对象进行必要的检查。
   - 使用适当的异常处理，避免程序意外终止。

7. **单元测试（Unit Tests）**
   - 每个主要功能都应编写对应的单元测试。
   - 确保函数在正常和异常情况下都能正确运行。

8. **代码风格**
   - 遵循 Python PEP 8 编码规范。
   - 保持代码格式统一，避免不必要的复杂结构。

## Building matching and change detection

Part 2 takes two GeoDataFrames of building footprints in the same metre-based
projected CRS. `match_buildings` finds overlapping candidates with a spatial
index, scores them by intersection over union (IoU), and assigns one-to-one
matches in descending IoU order. The default IoU threshold is `0.5`.

```python
from urbanchangepy.matching.building_matching import match_buildings
from urbanchangepy.matching.change_detection import detect_changes

matches = match_buildings(footprints_t1, footprints_t2, iou_threshold=0.5)
changes = detect_changes(footprints_t1, footprints_t2, matches)
```

The output is a GeoDataFrame with a change type, footprint areas at both times,
area change in square metres, match IoU, and geometry. Unmatched footprints are
labelled `possibly_added` or `possibly_removed`.

### Tests and sample evaluation

With the project environment active, run these commands from the repository root:

```bash
python -m pytest tests/test_building_change_detection.py -q
python evaluate_sample_matching.py
```

The evaluation uses `labels_match` from the SpaceNet 7 sample AOI
`L15-0506E-1204N_2027_3374_13` for January and February 2018. Matching uses geometry;
building IDs are used only to score the predicted pairs. At an IoU threshold
of 0.5, all 2,273 predicted pairs matched the 2,273 reference pairs, giving
100% precision and 100% recall for this sample and month pair.