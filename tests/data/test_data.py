import io
import json
import random
import tarfile
import zipfile
from pathlib import Path

import pytest

from codeplag.data import (EASY_NEGATIVE, HARD_NEGATIVE, OBFUSCATED, PLAGIARISED, Anonymiser, Pair, Program,
                           build_pairs, load_bigclonebench, load_irplag, load_jsonl, load_poj104, save_jsonl,
                           split_problems, split_problems_by_dataset)
from codeplag.types import Language


def test_split_by_problem_ratios_and_determinism():
    problems = [f"p{i}" for i in range(100)]
    a, b = split_problems(problems, seed=1), split_problems(problems, seed=1)
    assert a == b
    counts = {s: sum(v == s for v in a.values()) for s in ("train", "val", "test")}
    assert counts == {"train": 70, "val": 15, "test": 15}
    assert set(split_problems(["x", "y", "z"]).values()) == {"train", "val", "test"}


def _programs():
    progs = []
    for p in range(10):
        for author in range(4):
            orig = Program(f"p{p}/a{author}", f"p{p}", "python", "x = 1", "t", author=str(author))
            progs.append(orig)
            progs.append(Program(f"{orig.id}~v0", f"p{p}", "python", "x = 2", "t", family_id=orig.id, transforms=["T2"]))
    return progs


def test_pairs_never_cross_splits_and_negatives_are_independent():
    progs = _programs()
    by_id = {p.id: p for p in progs}
    split_of = split_problems({p.problem_id for p in progs}, seed=0)
    pairs = build_pairs(progs, split_of, random.Random(0))
    kinds = {p.kind for p in pairs}
    assert kinds == {OBFUSCATED, HARD_NEGATIVE, EASY_NEGATIVE}
    for pair in pairs:
        a, b = by_id[pair.a], by_id[pair.b]
        assert split_of[a.problem_id] == split_of[b.problem_id] == pair.split
        if pair.kind == HARD_NEGATIVE:
            assert a.problem_id == b.problem_id and a.family_id != b.family_id and pair.label == 0
        if pair.kind == EASY_NEGATIVE:
            assert a.problem_id != b.problem_id
        if pair.kind == OBFUSCATED:
            assert b.family_id == a.id and pair.label == 1 and pair.transforms == ["T2"]
    # Acceptance: no problem appears in two splits.
    problems_by_split = {}
    for pair in pairs:
        for pid in (by_id[pair.a].problem_id, by_id[pair.b].problem_id):
            problems_by_split.setdefault(pid, set()).add(pair.split)
    assert all(len(s) == 1 for s in problems_by_split.values())
    assert len({p.key for p in pairs}) == len(pairs)


def test_jsonl_round_trip(tmp_path):
    progs = _programs()[:3]
    save_jsonl(progs, tmp_path / "p.jsonl")
    assert load_jsonl(tmp_path / "p.jsonl", Program) == progs


def _irplag_zip(tmp_path):
    path = tmp_path / "IR-Plag-Dataset.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for case in ("case-01", "case-02"):
            zf.writestr(f"IR-Plag-Dataset/{case}/Original/T.java", "class T {}")
            for n in ("01", "13", "15"):
                zf.writestr(f"IR-Plag-Dataset/{case}/non-plagiarized/{n}/T.java", f"class T{n} {{}}")
            for level in ("L1", "L6"):
                zf.writestr(f"IR-Plag-Dataset/{case}/plagiarized/{level}/01/T.java", "class T { }")
    return path


def test_irplag_loader(tmp_path):
    programs, pairs = load_irplag(_irplag_zip(tmp_path))
    ids = {p.id for p in programs}
    assert "irplag/case-01/original" in ids
    assert "irplag/case-02/non-plagiarized/15" not in ids  # README: 13 and 15 alike in case-02
    assert "irplag/case-01/non-plagiarized/15" in ids
    assert {p.level for p in pairs} == {"L1", "L6"} and all(p.kind == PLAGIARISED and p.label == 1 for p in pairs)
    variant = next(p for p in programs if p.id.endswith("plagiarized/L1/01"))
    assert variant.family_id == "irplag/case-01/original"


def test_poj104_loader_detects_language(tmp_path):
    path = tmp_path / "programs.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        for name, text in [("ProgramData/1/10.txt", "#include <iostream>\nint main(){std::cout<<1;}"),
                           ("ProgramData/1/11.txt", "#include <stdio.h>\nint main(){printf(\"1\");}"),
                           ("ProgramData/2/5.txt", "int main(){return 0;}")]:
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    programs = {p.id: p for p in load_poj104(path)}
    assert programs["poj104/1/10"].language == "cpp"
    assert programs["poj104/1/11"].language == "c"
    assert programs["poj104/2/5"].problem_id == "poj104/2"


def test_bigclonebench_loader(tmp_path):
    (tmp_path / "data.jsonl").write_text(json.dumps({"idx": "1", "func": "void a(){}"}) + "\n"
                                         + json.dumps({"idx": "2", "func": "void b(){}"}) + "\n")
    (tmp_path / "train.txt").write_text("1\t2\t1\n")
    (tmp_path / "test.txt").write_text("2\t1\t0\n")
    programs, pairs = load_bigclonebench(tmp_path)
    assert len(programs) == 2
    assert [(p.split, p.label) for p in pairs] == [("train", 1), ("test", 0)]


def test_anonymiser_removes_personal_data():
    anon = Anonymiser(["Rahul Sharma"])
    code = ('// Author: Rahul Sharma, roll 21CSE045, rahul@example.com\n'
            'public class RahulAssignment {\n'
            '    static String owner = "rahul@example.com";\n'
            '    public static void main(String[] a) { int sharmaCount = 1; System.out.println(sharmaCount); }\n}\n')
    out = anon.scrub_source(code, Language.JAVA)
    lowered = out.lower()
    assert "rahul" not in lowered and "sharma" not in lowered and "21cse045" not in lowered
    assert "example.com" not in out
    assert "System.out.println" in out and "class " in out


def test_split_by_dataset_gives_small_dataset_every_split():
    problems = [("big", f"big/{i}") for i in range(104)] + [("small", f"small/{i}") for i in range(7)]
    split_of = split_problems_by_dataset(problems, seed=0)
    small = [split_of[f"small/{i}"] for i in range(7)]
    assert sorted(small) == ["test", "train", "train", "train", "train", "train", "val"]
    with pytest.raises(ValueError):
        split_problems_by_dataset([("a", "p"), ("b", "p")] + [("a", f"x{i}") for i in range(5)], seed=3)
