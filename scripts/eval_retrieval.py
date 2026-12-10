"""MAP@R retrieval on the POJ-104 test programs (originals + obfuscated variants), pre-trained vs fine-tuned.

    .venv/bin/python scripts/eval_retrieval.py

Two relevance definitions:
* family  - a query's relevant items are the other members of its family (the original and its disguised
            copies): copy retrieval, the plagiarism task;
* problem - every program of the same problem is relevant (CodeXGLUE POJ-104 clone detection), which our
            fine-tuning deliberately unlearns: independent solutions are pushed apart.
Writes experiments/results/exp_retrieval_map_at_r.csv.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from codeplag.data import Program, load_jsonl
from codeplag.eval import metrics as M
from codeplag.semantic import Encoder
from codeplag.semantic.train import clean_program

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    data = ROOT / "data" / "processed"
    test_problems = {p["problem_a"] for p in map(json.loads, (data / "pairs.jsonl").read_text().splitlines())
                     if p["split"] == "test" and p["problem_a"].startswith("poj104/")}
    progs = [p for p in load_jsonl(data / "programs.jsonl", Program) if p.problem_id in test_problems]
    texts = [clean_program(p) for p in progs]
    fam = [p.family_id for p in progs]
    prob = [p.problem_id for p in progs]
    multi = {f for f in fam if fam.count(f) > 1}
    rows = []
    for name, path in (("pre-trained UniXcoder", "microsoft/unixcoder-base"),
                       ("fine-tuned (unixcoder-codeplag)", str(ROOT / "models" / "unixcoder-codeplag"))):
        emb = Encoder(path, batch_size=32).embed(texts)
        idx = [i for i, f in enumerate(fam) if f in multi]
        rows.append({"model": name, "programs": len(progs), "problems": len(test_problems),
                     "map_at_r_family": M.map_at_r(emb[idx], [fam[i] for i in idx]),
                     "map_at_r_problem": M.map_at_r(emb, prob)})
        print(rows[-1], flush=True)
    from run_experiments import write_csv

    write_csv("exp_retrieval_map_at_r.csv", rows)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
