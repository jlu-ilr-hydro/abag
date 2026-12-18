ABAG Sphinx documentation
=========================

Extract these files into the existing doc/ directory beside abag/.
Existing files with the same names may be overwritten.

From the project root, in the environment containing ABAG's dependencies:

    python -m pip install -r doc/requirements-docs.txt
    python -m sphinx -b html -n doc doc/_build/html

Open doc/_build/html/index.html in a browser.

If the documented package was generated into a different directory, ensure
the desired abag/ directory is next to doc/, or adjust ROOT in doc/conf.py.

Sphinx autodoc imports the listed modules. All their required dependencies
must be present. The build avoids importing abag.boxes directly because that
module loads a Shapefile at import time; boxes is documented manually.
The Python source and runtime data are not included in this archive.
