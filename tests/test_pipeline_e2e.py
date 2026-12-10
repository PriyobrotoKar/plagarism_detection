"""End-to-end: a small mixed-language cohort through the CLI produces results.json and index.html."""

import json
import random
import shutil
from pathlib import Path

from typer.testing import CliRunner

from codeplag.cli import app
from codeplag.obfuscate import obfuscate

SEEDS = Path(__file__).resolve().parent / "fixtures" / "seeds"
runner = CliRunner()


def make_cohort(root: Path) -> Path:
    cohort = root / "cohort"
    for f in sorted(SEEDS.glob("*/*")):
        student = cohort / f"{f.parent.name}_{f.stem}"
        student.mkdir(parents=True)
        shutil.copy(f, student / f.name)
    variant = obfuscate((SEEDS / "java" / "Primes.java").read_text(), "java", random.Random(4), allowed=["T2", "T6", "T10"])
    (cohort / "student_x").mkdir()
    (cohort / "student_x" / "Primes.java").write_text(variant.source)
    return cohort


def test_analyze_end_to_end(tmp_path):
    cohort = make_cohort(tmp_path)
    out = tmp_path / "report"
    result = runner.invoke(app, ["analyze", str(cohort), "--no-semantic", "--out", str(out)])
    assert result.exit_code == 0, result.output
    data = json.loads((out / "results.json").read_text())
    assert (out / "index.html").exists() and data["n_submissions"] == 13
    top = data["pairs"][0]
    assert {top["a"], top["b"]} == {"java_Primes", "student_x"} and top["flagged"]
    assert set(data["timings"]) >= {"preprocess", "lexical", "structural", "fusion", "clustering"}


def test_compare_obfuscate_and_archive(tmp_path):
    src = SEEDS / "c" / "primes.c"
    result = runner.invoke(app, ["obfuscate", str(src), "--transforms", "T2,T8", "--seed", "3"])
    assert result.exit_code == 0
    variant = tmp_path / "v.c"
    variant.write_text(result.stdout)
    result = runner.invoke(app, ["compare", str(src), str(variant), "--no-semantic", "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["features"]["struct_gst"] > 0.7
    cohort = make_cohort(tmp_path)
    idx = tmp_path / "archive.idx"
    assert runner.invoke(app, ["index-archive", str(cohort), "--out", str(idx), "--prefix", "2024/"]).exit_code == 0
    out = tmp_path / "r2"
    result = runner.invoke(app, ["analyze", str(cohort), "--no-semantic", "--archive", str(idx), "--out", str(out), "--no-html"])
    assert result.exit_code == 0, result.output
    matches = json.loads((out / "results.json").read_text())["archive_matches"]
    assert any(m["a"] == "c_primes" and m["b"] == "2024/c_primes" for m in matches)
