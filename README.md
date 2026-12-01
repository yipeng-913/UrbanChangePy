# UrbanChangePy
**A Python geospatial library for multi-temporal urban building change detection and spatial analysis.**

## Dataset
The project uses the SpaceNet 7 – Multi-Temporal Urban Development Dataset for development and testing.The dataset provides monthly satellite imagery and corresponding building footprint annotations.The current development uses the SpaceNet 7 data, including:
- GeoTIFF satellite imagery
- Building footprint annotations in GeoJSON format, with building IDs for multi-temporal matching
- Usable Data Masks (UDM)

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