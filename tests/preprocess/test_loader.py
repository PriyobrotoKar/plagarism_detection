import zipfile

import pytest

from codeplag.preprocess import load_submissions, load_template
from codeplag.types import Language


def _write(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def test_flat_directory(tmp_path):
    _write(tmp_path, {"alice.py": "x=1", "bob.py": "y=2", "notes.txt": "ignore"})
    subs = load_submissions(tmp_path)
    assert [s.id for s in subs] == ["alice", "bob"]
    assert all(s.language is Language.PYTHON for s in subs)


def test_folder_per_student_sorted_files(tmp_path):
    _write(tmp_path, {"alice/z.c": "int z;", "alice/a.c": "int a;", "bob/main.c": "int m;"})
    subs = load_submissions(tmp_path)
    assert [s.id for s in subs] == ["alice", "bob"]
    assert [f.path.name for f in subs[0].files] == ["a.c", "z.c"]


def test_zip_with_wrapper_folder_and_junk(tmp_path):
    zpath = tmp_path / "hw1.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.writestr("hw1/alice/Main.java", "class Main{}")
        zf.writestr("hw1/bob/Main.java", "class Main{}")
        zf.writestr("__MACOSX/hw1/alice/._Main.java", "junk")
        zf.writestr("hw1/bob/.hidden/X.java", "class X{}")
    subs = load_submissions(zpath)
    assert [s.id for s in subs] == ["alice", "bob"]
    assert all(len(s.files) == 1 for s in subs)
    assert subs[0].language is Language.JAVA


def test_language_filter_and_header_handling(tmp_path):
    _write(tmp_path, {
        "alice/main.cpp": "int main(){}", "alice/util.h": "int f();", "alice/run.py": "x=1",
        "bob/main.cpp": "int main(){}",
    })
    subs = load_submissions(tmp_path, lang="cpp")
    assert [f.path.name for f in subs[0].files] == ["main.cpp", "util.h"]
    assert subs[0].language is Language.CPP


def test_auto_detect_prefers_cpp_over_c(tmp_path):
    _write(tmp_path, {"alice/main.cpp": "int main(){}", "alice/util.h": "int f();", "bob/b.c": "int b;"})
    assert load_submissions(tmp_path)[0].language is Language.CPP


def test_bom_stripped(tmp_path):
    (tmp_path / "a.py").write_bytes(b"\xef\xbb\xbfx = 1\n")
    assert load_submissions(tmp_path)[0].files[0].text == "x = 1\n"


def test_template_loading(tmp_path):
    _write(tmp_path, {"starter/Main.java": "class Main{}"})
    tpl = load_template(tmp_path / "starter")
    assert tpl.language is Language.JAVA and len(tpl.files) == 1
    with pytest.raises(ValueError):
        load_template(tmp_path / "starter", lang="python")
