"""Sphinx configuration for the ABAG package."""
import sys
from pathlib import Path

# conf.py is in doc/, beside the abag/ package directory.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

project = "ABAG"
author = "Philipp Kraft"
copyright = "2026, Philipp Kraft"
language = "en"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]
autodoc_member_order = "bysource"
autodoc_default_options = {
    "members": True,
    "undoc-members": True,
    "show-inheritance": True,
}
autoclass_content = "both"
napoleon_numpy_docstring = True
napoleon_google_docstring = True

templates_path = []
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
html_theme = "pydata_sphinx_theme"
