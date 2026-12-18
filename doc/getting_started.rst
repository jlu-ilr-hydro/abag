Getting started
===============

Environment
-----------

Use the Python environment in which the package and its dependencies are
installed. The author reports Python 3.14 as the project environment, but
exact package versions and fresh-install compatibility have not been verified.

Input data
----------

The analysis requires prepared geospatial input data. Some paths in the code
refer to the original institutional environment and need to be adapted.
Agroforestry scenarios also require ``P_af.parquet`` alongside
``scenarios.py``. The underlying report and dataset preparation notes are
still to be added.

Documentation build
-------------------

Sphinx imports the documented Python modules. Their dependencies must therefore
be installed in the build environment. The ``abag.boxes`` module is described
manually rather than imported by Sphinx because its import reads a Shapefile
and constructs data immediately.

.. note::

   The API reference reflects the docstrings in the package directory adjacent
   to this documentation. If the documented package was created in a separate
   directory, place that package at the expected location or adjust the
   source path in ``conf.py``.
