"""Package trained models for a GitHub release, and install them from one.

    .venv/bin/python scripts/package_models.py pack                 # -> dist/codeplag-models-<version>.tar.gz + .sha256
    .venv/bin/python scripts/package_models.py unpack FILE.tar.gz   # verifies the checksum, extracts into models/

The archive holds models/unixcoder-codeplag (fine-tuned encoder weights, tokenizer, training.json) and
models/fusion (bundle.pkl, bundle.json, report.json). Only unpack archives you trust: bundle.pkl is a
pickle and runs code when loaded.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import tarfile
from pathlib import Path

from codeplag import __version__

ROOT = Path(__file__).resolve().parent.parent
MODELS = ("unixcoder-codeplag", "fusion")
SKIP = {"train_log.jsonl"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pack(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"codeplag-models-{__version__}.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        for name in MODELS:
            d = ROOT / "models" / name
            if not d.is_dir():
                raise SystemExit(f"missing {d}: train it first (docs/reproduce.md)")
            for f in sorted(d.rglob("*")):
                if f.is_file() and f.name not in SKIP:
                    tar.add(f, arcname=f"models/{f.relative_to(ROOT / 'models')}")
    digest = sha256(out)
    out.with_suffix(out.suffix + ".sha256").write_text(f"{digest}  {out.name}\n")
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB) sha256 {digest}")
    return out


def unpack(archive: Path) -> None:
    check = archive.with_suffix(archive.suffix + ".sha256")
    if check.exists():
        expected = check.read_text().split()[0]
        if sha256(archive) != expected:
            raise SystemExit("checksum mismatch: refusing to extract")
    with tarfile.open(archive) as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.startswith("models/") and ".." not in m.name]
        tar.extractall(ROOT, members=members, filter="data")
    print(f"extracted {len(members)} files into {ROOT / 'models'}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--out", type=Path, default=ROOT / "dist")
    u = sub.add_parser("unpack")
    u.add_argument("archive", type=Path)
    args = ap.parse_args()
    if args.cmd == "pack":
        pack(args.out)
    else:
        unpack(args.archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
