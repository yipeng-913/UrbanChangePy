# 成员 2 四模块实现 — 衔接说明

## 安装方式

此目录是覆盖包，不是完整仓库。以包含成员 1 的 `main` 或现有成员 2
分支为基础，将本包的 `src/urbanchangepy/matching/`、新增测试和评估脚本
复制到项目根目录。保留 `preprocessing/` 下所有现有文件。将
`README_part2.md` 的内容加入原 `README.md`（如果原来已经有成员 2 章节，
替换该章节而非重复追加）。`pyproject.toml` 基于核对时 main 版本，只增加
`pandas`、`pyproj`；若组员之后修改了配置，请只合并这两个依赖。

如果在现有 `building-matching` 分支继续开发，原来的
`tests/test_building_change_detection.py` 使用旧的 `possibly_added` /
`possibly_removed` 等分类名。新版本的 `test_change_detection.py`、
`test_building_matching.py` 和 `test_observation.py` 已覆盖相同主题及新增逻辑；
请删除或更新旧测试文件以避免旧接口断言冲突。不要删除成员 1 的测试。

## 接口标记（源代码注释均为英文）

- `PERSON 1 REUSE`: 直接 import 并调用成员 1 已有函数，不重写算法。
- `PERSON 1 INTERFACE`: 为遵循成员 1 的数据契约新增的适配代码。
- `PERSON 2`: 成员 2 新增的核心处理算法。

核对依据：GitHub `main` 的 README（blob b45f8e6）和四个预处理文件：
`raster.py` ea6f241, `vector.py` 55926e4, `validation.py` dd94816,
`temporal.py` 526f5d6。

| Person 1 原接口 | Person 2 使用位置 | 作用 |
| --- | --- | --- |
| `TemporalData` | change_detection.py | 使用 period/footprints/udm/image 等原有字段 |
| `load_validated_temporal_series()` | README 示例、集成测试 | 使用原始数据加载与时间序列管理 |
| `validate_temporal_data()` | change_detection.py | 复用月度空间对齐及数据检查 |
| `validate_crs()` | building_matching.py、observation.py | 检查 CRS、输入类型和 CRS 一致性 |
| `reproject_vector()` | change_detection.py、observation.py、评估脚本 | 将两期数据投影到同一 CRS 或 UDM CRS |
| `validate_geometries()` | building_matching.py | 检查空/缺失/非法几何 |
| `usable_pixel_mask()` | observation.py | 直接使用成员1对 UDM 的解码规则 |
| `check_building_ids()` | evaluation.py | 验证 labels_match 中真实 ID |
| `load_building_footprints()` | evaluate_sample_matching.py | 原有 GeoJSON 读取函数 |
| `TemporalData.close()` | README 示例、集成测试 | 保留调用者对栅格资源的管理责任 |

## 开发顺序

1. `building_matching.py` + `test_building_matching.py`：IoU、空间索引、贪心匹配。
2. `change_detection.py` + `test_change_detection.py`：四种初步变化分类。
3. `observation.py` + `test_observation.py`：像素中心统计和 uncertain。
4. `evaluation.py` + `test_evaluation.py`：reference ID 评估。
5. 完善 `change_detection.py` 中 `analyze_building_changes()`、`__init__.py`、
   集成测试和评估脚本，然后在真实仓库完整运行测试。

如果按顺序逐个开发，注意 `__init__.py` 和 `change_detection.py` 的完整交付版
会导入其他模块；应先创建全部模块，再运行各文件的单独测试，或在开发过程中
最后添加公共导入与集成函数。

## 验证情况及限制

本地使用 GeoPandas 1.1.2、Shapely 2.1.2、Rasterio 1.5.0、
Pandas 2.2.3、PyProj 3.7.2、NumPy 2.3.5，运行了 15 个新增测试函数，
全部通过。由于当前运行容器无法直接克隆 GitHub，这次验证采用根据已读取
成员1源码复现的临时接口和合成数据（不是 Git 仓库原样克隆）。临时复现代码
不包含在交付包中，也不能替换成员1源码。真实 main 上完整回归测试、
真实 SpaceNet 7 运行和算法阈值评估仍须执行。

注意：成员1当前的 `check_spatial_overlap` 拒绝空 GeoDataFrame；低层匹配
支持空数据，但完整 pipeline 沿用成员1的限制，不擅自修改其行为。

推荐在真实仓库运行：

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
python evaluate_sample_matching.py
```

上述评估脚本只评估匹配对，不评价真实新建/拆除的准确率。80% UDM、0.50 IoU、
0.95 unchanged IoU、5% 面积容差属于初始设计决策，应在多月份真实数据上验证。
