import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.dirname(HERE))  # Python/ (nba_pipeline)
sys.path.insert(0, HERE)                    # synthetic_data

from synthetic_data import make_gamelogs  # noqa: E402


@pytest.fixture(scope="session")
def raw_gamelogs():
    import pandas as pd
    data = make_gamelogs()
    return pd.concat([data['2024-25'], data['2025-26']], ignore_index=True)


@pytest.fixture(scope="session")
def features(raw_gamelogs):
    from nba_pipeline.features import build_features
    return build_features(raw_gamelogs)


@pytest.fixture
def fake_nba_api(monkeypatch):
    """Serve synthetic data instead of calling stats.nba.com."""
    from nba_api.stats.endpoints import playergamelogs
    data = make_gamelogs()
    calls = []

    class Fake:
        """Synthetic seasons are all regular-season games, so Play-In and
        Playoff requests return no rows, like a season still in progress."""
        def __init__(self, season_nullable=None, timeout=None, **kwargs):
            calls.append((season_nullable, kwargs))
            if season_nullable not in data:
                raise ConnectionError("no data")
            self.df = data[season_nullable].copy()
            if kwargs.get("season_type_nullable") not in (None, "Regular Season"):
                self.df = self.df.iloc[0:0]

        def get_data_frames(self):
            return [self.df]

    monkeypatch.setattr(playergamelogs, "PlayerGameLogs", Fake)
    monkeypatch.setenv("NBA_API_PAUSE", "0")
    monkeypatch.setenv("NBA_SEASONS", "2024-25,2025-26")
    return calls
