"""Download public benchmarks into data/raw/. Nothing is downloaded unless a dataset is named.

    .venv/bin/python scripts/download_datasets.py irplag bigclonebench
    .venv/bin/python scripts/download_datasets.py poj104      # needs `pip install gdown` (Google Drive)

Sources:
  irplag         github.com/oscarkarnalim/sourcecodeplagiarismdataset  (IR-Plag-Dataset.zip, ~370 KB, Apache-2.0)
  bigclonebench  github.com/microsoft/CodeXGLUE, Clone-detection-BigCloneBench/dataset
                 (data.jsonl + train/valid/test.txt, ~48 MB, MIT)
  poj104         Google Drive file linked from CodeXGLUE's Clone-detection-POJ-104 README (programs.tar.gz)
  soco           not publicly downloadable (FIRE 2014 organisers); place a copy in data/raw/soco/ by hand
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
IRPLAG = "https://github.com/oscarkarnalim/sourcecodeplagiarismdataset/raw/HEAD/IR-Plag-Dataset.zip"
BCB = "https://github.com/microsoft/CodeXGLUE/raw/main/Code-Code/Clone-detection-BigCloneBench/dataset/{}"
POJ_DRIVE_ID = "0B2i-vWnOu7MxVlJwQXN6eVNONUU"


def fetch(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"  exists: {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  {url} -> {dest}")
    with urllib.request.urlopen(url, timeout=60) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f)
    tmp.rename(dest)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("datasets", nargs="+", choices=["irplag", "bigclonebench", "poj104", "soco"])
    args = ap.parse_args()
    for name in args.datasets:
        print(name)
        if name == "irplag":
            fetch(IRPLAG, RAW / "irplag" / "IR-Plag-Dataset.zip")
        elif name == "bigclonebench":
            for f in ("data.jsonl", "train.txt", "valid.txt", "test.txt"):
                fetch(BCB.format(f), RAW / "bigclonebench" / f)
        elif name == "poj104":
            dest = RAW / "poj104" / "programs.tar.gz"
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run([sys.executable, "-m", "gdown", POJ_DRIVE_ID, "-O", str(dest)], check=True)
        else:
            print("  SOCO must be obtained from the FIRE 2014 organisers and placed in data/raw/soco/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
