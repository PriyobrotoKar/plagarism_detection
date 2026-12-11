"""Score the validation and test pairs with the real JPlag and Dolos tools (Stage 11 baselines).

    java -version                                    # JPlag 6 needs Java 21+
    gh release download v6.3.0 -R jplag/JPlag -p 'jplag-6.3.0-jar-with-dependencies.jar' -D ~/baselines
    (cd ~/baselines && npm install @dodona/dolos@2.10.0)
    .venv/bin/python scripts/eval_external_baselines.py \
        --jplag ~/baselines/jplag-6.3.0-jar-with-dependencies.jar --dolos ~/baselines/node_modules/.bin/dolos
    .venv/bin/python scripts/run_experiments.py      # picks up data/processed/external_scores.jsonl

Both tools are run the way an instructor would run them: once per assignment (here: per problem, on
every program of that problem that occurs in a validation or test pair), with default settings. Pairs
of two different problems (easy negatives) are scored in extra batches of up to 60 pairs. Both tools
compare a pair independently of the rest of the batch, except Dolos's default filter that ignores
fingerprints occurring in more than 90% of the files of a run (the per-assignment setting keeps its
intended meaning: code everybody wrote).

C and C++ are analysed together with each tool's C++ front-end (POJ-104 mixes the two; C is almost
always valid C++). A Java program against a C/C++ program cannot be compared by either tool: score 0
(such pairs are all negatives). A pair a tool does not report, or a program it cannot parse, scores 0;
the counts are printed and stored in the output.

JPlag's C/C++ front-end emits coarse, statement-level tokens (a POJ-104 program has 30-60), so its
default minimum match of 12 tokens can miss disguised copies of short programs entirely. It is therefore
also run with smaller minimum matches (--jplag-min-tokens); run_experiments.py reports the default and
the variant that is best on the validation split.

Writes data/processed/external_scores.jsonl: {"a", "b", "jplag_avg", "jplag_max", "dolos",
"jplag_avg_t<N>"...} per pair.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAMILY = {"c": "cpp", "cpp": "cpp", "java": "java"}
EXT = {"cpp": ".cpp", "java": ".java"}


def batches(pairs: list[dict], progs: dict[str, dict], easy_chunk: int) -> list[tuple[str, list[str], list[tuple[str, str]]]]:
    """(language family, program ids, pairs to read back) per tool run."""
    by_problem: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    within: dict[tuple[str, str], list[tuple[str, str]]] = collections.defaultdict(list)
    across: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for p in pairs:
        a, b = progs[p["a"]], progs[p["b"]]
        fam_a, fam_b = FAMILY[a["language"]], FAMILY[b["language"]]
        if fam_a != fam_b:
            continue
        if a["problem_id"] == b["problem_id"]:
            key = (fam_a, a["problem_id"])
            by_problem[key] |= {p["a"], p["b"]}
            within[key].append((p["a"], p["b"]))
        else:
            across[fam_a].append((p["a"], p["b"]))
    out = [(fam, sorted(ids), within[(fam, prob)]) for (fam, prob), ids in sorted(by_problem.items())]
    for fam, prs in sorted(across.items()):
        for i in range(0, len(prs), easy_chunk):
            chunk = prs[i:i + easy_chunk]
            out.append((fam, sorted({x for pr in chunk for x in pr}), chunk))
    return out


def run_jplag(jar: Path, fam: str, files: dict[str, Path], work: Path, min_tokens: int | None = None) -> dict[frozenset, tuple[float, float]]:
    res = work / f"jplag{min_tokens or ''}"
    cmd = ["java", "-jar", str(jar), "-l", fam, "-M", "RUN", "--csv-export", "-n", "-1", "--overwrite",
           *(["-t", str(min_tokens)] if min_tokens else []), "-r", str(res), str(work / "in")]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    csv_path = res / "results.csv"
    if not csv_path.exists():
        raise RuntimeError(f"JPlag failed:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
    name_to_id = {f.name: sid for sid, f in files.items()}
    out = {}
    with csv_path.open() as f:
        for row in csv.DictReader(f):
            a, b = name_to_id.get(row["submissionName1"]), name_to_id.get(row["submissionName2"])
            if a and b:
                out[frozenset((a, b))] = (float(row["averageSimilarity"]), float(row["maxSimilarity"]))
    return out


def run_dolos(dolos: Path, fam: str, files: dict[str, Path], work: Path) -> dict[frozenset, float]:
    res = work / "dolos"
    cmd = [str(dolos), "run", "-f", "csv", "-l", fam, "-o", str(res), *[str(p) for p in files.values()]]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    csv_path = res / "pairs.csv"
    if not csv_path.exists():
        raise RuntimeError(f"Dolos failed:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
    path_to_id = {str(p): sid for sid, p in files.items()}
    out = {}
    with csv_path.open() as f:
        for row in csv.DictReader(f):
            a, b = path_to_id.get(row["leftFilePath"]), path_to_id.get(row["rightFilePath"])
            if a and b:
                out[frozenset((a, b))] = float(row["similarity"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jplag", type=Path, required=True, help="jplag-*-jar-with-dependencies.jar")
    ap.add_argument("--dolos", type=Path, required=True, help="the dolos executable (node_modules/.bin/dolos)")
    ap.add_argument("--pairs", type=Path, default=ROOT / "data" / "processed" / "features.jsonl")
    ap.add_argument("--programs", type=Path, default=ROOT / "data" / "processed" / "programs.jsonl")
    ap.add_argument("--splits", nargs="+", default=["val", "test"])
    ap.add_argument("--easy-chunk", type=int, default=60)
    ap.add_argument("--jplag-min-tokens", type=int, nargs="*", default=[6, 9],
                    help="extra JPlag runs with these minimum match lengths (default for C/C++: 12); "
                         "the best on validation is reported as a tuned variant")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "processed" / "external_scores.jsonl")
    args = ap.parse_args()

    pairs = []
    for line in args.pairs.read_text().splitlines():
        r = json.loads(line)
        if r["split"] in args.splits:
            pairs.append({"a": r["a"], "b": r["b"]})
    needed = {x for p in pairs for x in (p["a"], p["b"])}
    progs = {}
    for line in args.programs.read_text().splitlines():
        p = json.loads(line)
        if p["id"] in needed:
            progs[p["id"]] = p
    plan = batches(pairs, progs, args.easy_chunk)
    print(f"{len(pairs)} pairs, {len(progs)} programs, {len(plan)} runs per tool", flush=True)

    jplag: dict[frozenset, tuple[float, float]] = {}
    jplag_t: dict[int, dict[frozenset, float]] = {t: {} for t in args.jplag_min_tokens}
    dolos: dict[frozenset, float] = {}
    missing = collections.Counter()
    start = time.time()
    for i, (fam, ids, wanted) in enumerate(plan, 1):
        with tempfile.TemporaryDirectory(prefix="codeplag-ext-") as tmp:
            work = Path(tmp)
            (work / "in").mkdir()
            files = {}
            for n, sid in enumerate(ids):
                f = work / "in" / f"s{n:05d}{EXT[fam]}"
                f.write_text(progs[sid]["source"], encoding="utf-8")
                files[sid] = f
            j, d = run_jplag(args.jplag, fam, files, work), run_dolos(args.dolos, fam, files, work)
            for t in args.jplag_min_tokens:
                jt = run_jplag(args.jplag, fam, files, work, t)
                for a, b in wanted:
                    jplag_t[t][frozenset((a, b))] = jt.get(frozenset((a, b)), (0.0, 0.0))[0]
            for a, b in wanted:
                k = frozenset((a, b))
                if k in j:
                    jplag[k] = j[k]
                else:
                    missing["jplag"] += 1
                if k in d:
                    dolos[k] = d[k]
                else:
                    missing["dolos"] += 1
        print(f"[{i}/{len(plan)}] {fam} {len(ids)} programs, {len(wanted)} pairs  ({time.time() - start:.0f} s)", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        for p in pairs:
            k = frozenset((p["a"], p["b"]))
            ja, jm = jplag.get(k, (0.0, 0.0))
            f.write(json.dumps({"a": p["a"], "b": p["b"], "jplag_avg": ja, "jplag_max": jm, "dolos": dolos.get(k, 0.0),
                                **{f"jplag_avg_t{t}": jplag_t[t].get(k, 0.0) for t in args.jplag_min_tokens},
                                "scored_by": [t for t, m in (("jplag", jplag), ("dolos", dolos)) if k in m]}) + "\n")
    cross = sum(FAMILY[progs[p["a"]]["language"]] != FAMILY[progs[p["b"]]["language"]] for p in pairs)
    print(f"wrote {args.out}; cross-language pairs scored 0: {cross}; "
          f"same-language pairs a tool did not list (no overlap or unparsable; scored 0): {dict(missing)}", flush=True)
    return 0


if __name__ == "__main__":
    if shutil.which("java") is None:
        sys.exit("java not found")
    sys.exit(main())
