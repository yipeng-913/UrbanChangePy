# Merge into existing pyproject.toml

Add the following entries only if absent from `[project].dependencies`:

```toml
"pyproj",
"pandas",
"matplotlib",
```

The first two are already included in the Person 2 four-module package.
`matplotlib` is the new Person 3 dependency. GeoPandas, Shapely, Rasterio,
NumPy and pytest are already part of the project. Python 3.10+ remains the
project requirement. Do not overwrite existing project metadata.
