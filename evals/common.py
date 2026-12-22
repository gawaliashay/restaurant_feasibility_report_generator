# evals/common.py

"""Helpers shared by the eval scripts."""

import glob
import os

from src.configuration.config_loader import config_loader


def newest_file(folder_key: str, pattern: str) -> str:
    """Newest matching file in a folder from `paths` in configs.yaml (names carry the timestamp)."""
    folder = config_loader.get(f"paths.{folder_key}") or folder_key
    files = glob.glob(os.path.join(folder, pattern))
    if not files:
        raise SystemExit(f"No {pattern} in {folder}. Run the pipeline first.")
    return max(files)
