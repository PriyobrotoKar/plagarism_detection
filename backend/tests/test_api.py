"""API: upload -> job completes -> results, evidence, decisions, export, report files, deletion."""

import io
import random
import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from codeplag.obfuscate import obfuscate

SEEDS = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "seeds"
TOKEN = "test-token-123"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def cohort_zip(extra_variant=True) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for f in sorted(SEEDS.glob("c/*")) + sorted(SEEDS.glob("python/*")):
            zf.writestr(f"{f.parent.name}_{f.stem}/{f.name}", f.read_text())
        if extra_variant:
            v = obfuscate((SEEDS / "c" / "primes.c").read_text(), "c", random.Random(3), allowed=["T2", "T8"])
            zf.writestr("student_x/primes.c", v.source)
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path):
    settings = Settings(storage_dir=tmp_path / "storage", api_tokens=(TOKEN,), semantic_default=False)
    with TestClient(create_app(settings)) as c:
        yield c


def wait(client, analysis_id, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        a = client.get(f"/analyses/{analysis_id}", headers=AUTH).json()
        if a["status"] in ("done", "failed"):
            return a
        time.sleep(0.2)
    raise AssertionError("analysis did not finish")


def test_auth_required(client):
    assert client.get("/analyses").status_code == 401
    assert client.get("/analyses", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/health").status_code == 200


def test_full_flow(client):
    course = client.post("/courses", json={"name": "CS101"}, headers=AUTH).json()
    assignment = client.post(f"/courses/{course['id']}/assignments", json={"name": "A1", "language": "c"}, headers=AUTH).json()
    r = client.post("/analyses", headers=AUTH, files={"submissions": ("subs.zip", cohort_zip(), "application/zip")},
                    data={"assignment_id": assignment["id"], "semantic": "false", "archive": "true"})
    assert r.status_code == 202, r.text
    analysis = wait(client, r.json()["id"])
    assert analysis["status"] == "done", analysis["message"]
    assert analysis["n_submissions"] == 7 and analysis["n_flagged"] >= 1 and analysis["timings"]
    aid = analysis["id"]

    pairs = client.get(f"/analyses/{aid}/pairs", headers=AUTH).json()
    assert {pairs[0]["a"], pairs[0]["b"]} == {"c_primes", "student_x"} and pairs[0]["flagged"]
    assert [p["probability"] for p in pairs] == sorted((p["probability"] for p in pairs), reverse=True)
    assert sum(b["count"] for b in client.get(f"/analyses/{aid}/histogram", headers=AUTH).json()["bins"]) == len(pairs)
    clusters = client.get(f"/analyses/{aid}/clusters", headers=AUTH).json()
    assert clusters and set(clusters[0]["members"]) == {"c_primes", "student_x"}
    assert len(client.get(f"/analyses/{aid}/submissions", headers=AUTH).json()) == 7

    detail = client.get(f"/pairs/{pairs[0]['id']}", headers=AUTH).json()
    assert detail["a_files"][0]["text"] and detail["evidence"]["regions"] and detail["disclaimer"]

    d = client.post(f"/pairs/{pairs[0]['id']}/decision", json={"decision": "confirmed", "note": "same logic"}, headers=AUTH)
    assert d.status_code == 201
    assert client.post(f"/pairs/{pairs[0]['id']}/decision", json={"decision": "maybe"}, headers=AUTH).status_code == 422
    assert client.get(f"/analyses/{aid}/pairs", headers=AUTH).json()[0]["decision"] == "confirmed"
    export = client.get("/decisions/export", headers=AUTH).text.strip().splitlines()
    assert len(export) == 1 and '"label": 1' in export[0]
    client.post(f"/pairs/{pairs[0]['id']}/decision", json={"decision": "dismissed", "note": "shared starter"}, headers=AUTH)
    assert client.get(f"/analyses/{aid}/pairs", headers=AUTH).json()[0]["decision"] == "dismissed"
    assert len(client.get(f"/pairs/{pairs[0]['id']}", headers=AUTH).json()["decisions"]) == 2
    export = client.get("/decisions/export", headers=AUTH).text.strip().splitlines()
    assert len(export) == 1 and '"label": 0' in export[0]  # the latest decision is the label

    assert "Evidence, not a verdict" in client.get(f"/analyses/{aid}/report/index.html", headers=AUTH).text
    assert client.get(f"/analyses/{aid}/report/../../../etc/passwd", headers=AUTH).status_code == 404

    # a second run on the same assignment finds the first cohort in the archive
    r2 = client.post("/analyses", headers=AUTH, files={"submissions": ("subs.zip", cohort_zip(), "application/zip")},
                     data={"assignment_id": assignment["id"], "semantic": "false", "archive": "true"}).json()
    assert wait(client, r2["id"])["status"] == "done"
    archive_pairs = client.get(f"/analyses/{r2['id']}/pairs", params={"archive": True}, headers=AUTH).json()
    assert any(p["b"] == f"{aid}/c_primes" for p in archive_pairs)

    assert client.delete(f"/analyses/{aid}", headers=AUTH).status_code == 204
    assert client.get(f"/analyses/{aid}", headers=AUTH).status_code == 404
    assert client.get(f"/pairs/{pairs[0]['id']}", headers=AUTH).status_code == 404
    assert not (client.app.state.settings.storage_dir / "analyses" / aid).exists()


def test_bad_uploads(client):
    r = client.post("/analyses", headers=AUTH, files={"submissions": ("x.zip", b"not a zip", "application/zip")})
    assert r.status_code == 422
    r = client.post("/analyses", headers=AUTH, files={"submissions": ("s.zip", cohort_zip(), "application/zip")},
                    data={"language": "cobol"})
    assert r.status_code == 422
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", "no code here")
    r = client.post("/analyses", headers=AUTH, files={"submissions": ("s.zip", buf.getvalue(), "application/zip")},
                    data={"semantic": "false"})
    a = wait(client, r.json()["id"])
    assert a["status"] == "failed" and "need at least 2" in a["message"]


def test_times_are_utc(client):
    course = client.post("/courses", json={"name": "X"}, headers=AUTH).json()
    assert course["created"].endswith(("+00:00", "Z"))
