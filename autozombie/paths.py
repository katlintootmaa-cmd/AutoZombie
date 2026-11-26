"""Locate project files in source and packaged installs."""

import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory


BUNDLE_ROOT = Path(__file__).resolve().parent.parent
FROZEN = getattr(sys, "frozen", False)
ROOT = BUNDLE_ROOT
if FROZEN:
    local_app_data = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    ROOT = Path(local_app_data) / "AutoZombie"


def prepare_runtime_files() -> None:
    if not FROZEN:
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    for directory in ("assets", "configs"):
        destination = ROOT / directory
        if destination.is_dir():
            continue
        # Publish only complete directories, even when two instances start together.
        with TemporaryDirectory(dir=ROOT) as staging:
            source = Path(staging) / directory
            shutil.copytree(BUNDLE_ROOT / directory, source)
            try:
                source.rename(destination)
            except FileExistsError:
                if not destination.is_dir():
                    raise
