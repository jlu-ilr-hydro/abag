# ABAG: soil erosion assessment for Hesse

`abag` calculates spatially distributed estimates based on the German
Allgemeine Bodenabtragsgleichung (ABAG) and evaluates alternative land
management scenarios. It was developed for an erosion assessment in Hesse,
Germany, and uses geospatial data prepared for that study.

## Scope

The implementation derives rainfall erosivity (R), soil erodibility (K),
topographic factors (S and L), land-cover and management factors (C), and
support-practice factors (P). Besides a baseline, it implements scenarios for
contour farming, strip cropping, changed cropping or tillage, grassed
waterways and agroforestry.

The agroforestry scenarios use a lookup table of P factors derived from
OpenLISEM simulations and classified slope characteristics. These values are
relative, model-based estimates; they depend on the simulated events, their
weighting, soils and management assumptions. The report will document the
method and its limitations.

Results support screening and comparison; they do not replace site-specific
assessment or planning. The ABAG is not a prediction of a particular event.

## Status and citation

This documentation is a draft based on the source files supplied for the
report. Report citation: **[PLACEHOLDER: authors, title, institution, year,
URL or DOI]**.

## Requirements

The author reports using Python 3.14 with a current scientific Python
environment. The package declares Python 3.14 or newer. Exact dependency
versions and a lock file were not supplied. Compatibility with fresh
installations has not yet been tested.

The code directly imports NumPy, pandas, SciPy, GeoPandas, Shapely, pysheds,
xdem and Matplotlib. Running the box runner also requires Numba. Reading Excel
and Parquet requires suitable pandas engines, such as openpyxl and pyarrow.
MPI execution requires mpi4py and a working MPI implementation. The supplied
launch script configures Numba's TBB threading layer; that configuration
requires a working TBB installation.

Install the package and its runtime dependencies from the repository root:

```bash
python -m pip install .
```

For MPI or Numba TBB support, install the corresponding optional dependencies:

```bash
python -m pip install ".[mpi,tbb]"
```

## Input data

Input data are publicly available according to the author, but several inputs
must be prepared before use. Their acquisition, preprocessing and individual
licences still need to be documented. The code expects the following layout
under the `basepath` supplied to `HessenDataLoader`:

```text
Hessen/
├── ALKIS/hessen_ALKIS_tatsaechliche_nutzung.gpkg
├── BFD50.gpkg
├── DGM1/dgm5_Hessen.tif
└── invekos/
    ├── invekos.gpkg
    ├── ncode.xlsx
    └── nc-problems.xlsx
```

* `DGM1/dgm{resolution}_Hessen.tif` is the elevation raster; the default ABAG
  resolution is 5 m.
* `BFD50.gpkg` must provide the geometry layer `Bodenhauptgruppen_50000` and
  the horizon attribute table `Gesamt`, with the attributes expected by
  `factors.K`.
* The ALKIS layer must contain the `layer` and `vegetationsmerkmal` fields
  used by the code and include features whose layer name ends in
  `Landwirtschaft`.
* `invekos.gpkg` has one layer per year, named with the year. The lookup
  workbook must contain the `CFaktor`, `CFaktor_mulch` and `CFaktor_direct`
  columns needed for the corresponding scenarios. `nc-problems.xlsx` is
  used for years before 2016. The loader opens `ncode.xlsx` even when
  `join_ncode=False`.
* An R-factor raster is supplied separately to an R loader.
* `P_af.parquet` must reside alongside `scenarios.py`. It contains a `P`
  series indexed by measure and slope-class code. It is intended for
  publication but was not supplied with this documentation draft. The code
  that generates, cleans and completes the table has not been supplied.

The spatial datasets must use mutually compatible projected coordinates,
units and coverage. Verify CRS, extents, grid resolution and nodata handling
before running an analysis.

## Example: a single region

The paths and coordinates below are placeholders. The example illustrates the
API and has not been run against prepared inputs.

```python
from abag.abag import ABAG
from abag.hessendata import HessenDataLoader
from abag import factors, scenarios

source = HessenDataLoader(
    bbox=(500_000, 5_581_500, 504_000, 5_584_500),
    basepath="/path/to/Hessen",
    name="example",
)
model = ABAG(source, resolution=5, routing="dinf")
r_loader = factors.R_loader_HLNUG2022("/path/to/R_factor.tif")
r = factors.R(model, r_loader)

# Defaults to INVEKOS years 2016–2023, inclusive.
results = scenarios.ABAGScenarios(model, r, invekos_years=range(2016, 2024))
results.E.save("/path/to/output/")

# Requires abag/P_af.parquet. Available measure names come from that table.
agroforestry = scenarios.AF_Scenarios(results)
print(agroforestry.measures)
# agroforestry.get_E(agroforestry.measures[0]).save("/path/to/output/")
```

Create the output directory before saving. `prefix` is a literal filename
prefix, not automatically a directory separator; when saving into a
directory, include the trailing `/`. Output file names are
`{prefix}{source.name}.{factor_name}.tif`.

## Multiple boxes

`hessendata.BoxLoader` loads a GeoPackage with a box layer and an `index`
column. Its parent directory becomes the Hessen data base path. Use
`boxrunner.seq_box_runner` for sequential processing or
`boxrunner.openmpi_box_runner` under MPI; `parallel_box_runner` uses a local
multiprocessing pool. `AbagBoxRunner` calculates both ordinary and
agroforestry scenarios, so it requires `P_af.parquet` even if only standard
results are of interest.

`boxes.py` reads `ATKIS-BASIS-DLM/DLM_75003_AX_KOMMUNGEBIET.shp` and
constructs `gemeinden` and `boxes` at import time. That relative path must
exist in the current working directory. The original launch script uses an
institution-specific R-factor path and is not portable without adjustment.

## Interpretation and limitations

* `Enat` is computed as R × K × S. Erosion estimates additionally use L, C
  and any selected P factors.
* `C_no_HiC` replaces annual C values above 0.15 where Enat exceeds 27.5
  with 0.0785 before averaging over years. It is a scenario, not an
  observed change in management.
* `C_gw` assigns C = 0.004 where the **L factor** exceeds its threshold
  (default 4). It does not identify waterways from a land-use dataset.
  Some combined scenarios additionally apply a contour or strip P factor;
  inspect `scenarios.py` for the exact combinations.
* P factors from the agroforestry table are capped at 1 by `get_P`. Results
  rely on lookup coverage for the classified slope codes.
* The topography constructor changes its DEM array in place. Terrain
  processing and accumulation depend on raster resolution, routing,
  barriers and window extent.
* Methods and input tables have not been independently validated here.
  Large-area outputs need local interpretation, and data licences and the
  derivation of the P table must be checked before release.

## Licence

Original project code: MIT, copyright 2026 Philipp Kraft. The copied
`vectorized_mode` example in `slope_shape.py` retains its SciPy attribution
and BSD-3-Clause notice; see `THIRD_PARTY_NOTICES.md`. The code licence does
not automatically cover third-party datasets.
