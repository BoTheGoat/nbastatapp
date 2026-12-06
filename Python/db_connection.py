"""Kept for compatibility: older scripts import get_connection from here.

Connection settings now come from environment variables; see
nba_pipeline/config.py for the names and defaults.
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

from nba_pipeline.db import get_connection  # noqa: F401
