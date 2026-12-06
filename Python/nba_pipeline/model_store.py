"""Save and load trained models with a version and their evaluation."""
import json
import os
from datetime import datetime, timezone

import joblib

from .model import TrainedModels


def new_version():
    """A sortable version id, e.g. 20261206-031500 (UTC)."""
    return datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')


def save(trained: TrainedModels, version, out_dir, evaluation=None):
    """Write models/<version>.joblib and models/<version>.json. Returns the metadata."""
    model_dir = os.path.join(out_dir, 'models')
    os.makedirs(model_dir, exist_ok=True)
    joblib.dump(trained, os.path.join(model_dir, f'{version}.joblib'))
    meta = {
        'model_version': version,
        'trained_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'train_rows': trained.train_rows,
        'train_start': trained.train_start,
        'train_end': trained.train_end,
        'targets': list(trained.models),
        'features': trained.feature_columns,
        'evaluation': evaluation,
    }
    with open(os.path.join(model_dir, f'{version}.json'), 'w') as f:
        json.dump(meta, f, indent=2, default=str)
    return meta


def load(version, out_dir):
    return joblib.load(os.path.join(out_dir, 'models', f'{version}.joblib'))


def load_metadata(version, out_dir):
    with open(os.path.join(out_dir, 'models', f'{version}.json')) as f:
        return json.load(f)
