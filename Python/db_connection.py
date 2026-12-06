"""Kept for compatibility: older scripts import get_connection from here.

Connection settings now come from environment variables; see
nba_pipeline/config.py for the names and defaults.
"""
from nba_pipeline.db import get_connection  # noqa: F401
