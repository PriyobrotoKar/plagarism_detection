"""Anonymise departmental submissions before they leave the department (report §Departmental Dataset).

    .venv/bin/python scripts/anonymise_submissions.py IN_DIR_OR_ZIP OUT_DIR --roster names.txt \
        [--mapping ../private/mapping.csv]

Each submission (one file, or one folder per student) gets a random id; comments are removed; e-mails,
roll numbers and roster names are replaced in strings and identifiers. The id -> original-name mapping
is written only with --mapping, and must be stored separately from the anonymised data.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from codeplag.data.anonymise import Anonymiser, random_id
from codeplag.preprocess.loader import load_submissions


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--roster", type=Path, help="text file, one student name per line")
    ap.add_argument("--mapping", type=Path, help="where to write the id -> original mapping (keep private)")
    ap.add_argument("--lang", default=None)
    args = ap.parse_args()
    roster = [l.strip() for l in args.roster.read_text().splitlines() if l.strip()] if args.roster else []
    anon = Anonymiser(roster)
    rows = []
    for sub in load_submissions(args.source, args.lang):
        new_id = random_id()
        for i, f in enumerate(sub.files):
            name = f.path.name
            if anon.personal(f.path.stem):
                name = f"file{i + 1}{f.path.suffix}"
            text = anon.scrub_source(f.text, sub.language)
            if sub.language.value == "java" and f.path.stem != Path(name).stem:
                text = text.replace(f"class {f.path.stem}", f"class {Path(name).stem}")
            dest = args.out / new_id / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text)
        rows.append((new_id, sub.id))
    if args.mapping:
        args.mapping.parent.mkdir(parents=True, exist_ok=True)
        with args.mapping.open("w", newline="") as f:
            csv.writer(f).writerows([("anonymous_id", "original_id"), *rows])
    print(f"anonymised {len(rows)} submissions into {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
