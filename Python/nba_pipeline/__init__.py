"""Shared code for the NBA player projection pipeline.

The top-level scripts in Python/ (model_training.py, load_game_logs.py, ...)
are thin entry points that call into this package.
"""

import sys as _sys

if _sys.version_info < (3, 12):
    raise RuntimeError(
        f"This pipeline needs Python 3.12 or newer (numpy and scikit-learn in "
        f"requirements.txt do); this is Python {_sys.version.split()[0]}.")
