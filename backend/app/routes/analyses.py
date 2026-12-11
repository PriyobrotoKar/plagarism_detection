from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import require_instructor, sign_report_link, verify_report_link
from ..jobs import analysis_dir
from ..models import Analysis, Assignment, ClusterRow, Decision, PairResult, SubmissionRow
from ..schemas import AnalysisOut, ClusterOut, PairOut, SubmissionOut
from .deps import get_db

router = APIRouter(prefix="/analyses", tags=["analyses"], dependencies=[Depends(require_instructor)])
# Signed, expiring report links: authorised by the signature in the path, not by a bearer token.
public_router = APIRouter(prefix="/analyses", tags=["analyses"])
LANGS = {"c", "cpp", "java", "python"}


async def _save_zip(upload: UploadFile, dest: Path, limit_mb: int) -> None:
    size = 0
    with dest.open("wb") as f:
        while chunk := await upload.read(1 << 20):
            size += len(chunk)
            if size > limit_mb << 20:
                raise HTTPException(413, f"upload larger than {limit_mb} MB")
            f.write(chunk)
    if not zipfile.is_zipfile(dest):
        raise HTTPException(422, f"{upload.filename or 'upload'} is not a ZIP archive")


@router.post("", response_model=AnalysisOut, status_code=202)
async def create_analysis(
    request: Request,
    submissions: UploadFile = File(..., description="ZIP: flat files or one folder per student"),
    template: UploadFile | None = File(None, description="Optional ZIP of instructor template code"),
    language: str | None = Form(None),
    name: str = Form(""),
    assignment_id: str | None = Form(None),
    semantic: bool | None = Form(None),
    archive: bool = Form(False, description="Compare with (and add to) the assignment's archive"),
    db: Session = Depends(get_db),
):
    settings = request.app.state.settings
    if language and language not in LANGS:
        raise HTTPException(422, f"language must be one of {sorted(LANGS)}")
    if assignment_id and db.get(Assignment, assignment_id) is None:
        raise HTTPException(404, "assignment not found")
    if archive and not assignment_id:
        raise HTTPException(422, "archive comparison needs an assignment_id")
    analysis = Analysis(name=name or (submissions.filename or ""), language=language, assignment_id=assignment_id,
                        settings={"semantic": settings.semantic_default if semantic is None else semantic,
                                  "archive": archive, "template": template is not None})
    db.add(analysis)
    db.flush()
    root = analysis_dir(settings, analysis.id)
    root.mkdir(parents=True, exist_ok=True)
    try:
        await _save_zip(submissions, root / "upload.zip", settings.max_upload_mb)
        if template is not None and template.filename:
            await _save_zip(template, root / "template.zip", settings.max_upload_mb)
    except HTTPException:
        db.rollback()
        shutil.rmtree(root, ignore_errors=True)
        raise
    db.commit()
    request.app.state.runner.submit(analysis.id)
    return analysis


@router.get("", response_model=list[AnalysisOut])
def list_analyses(db: Session = Depends(get_db)):
    return list(db.scalars(select(Analysis).order_by(Analysis.created.desc())))


def _get(db: Session, analysis_id: str) -> Analysis:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(404, "analysis not found")
    return analysis


@router.get("/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: str, db: Session = Depends(get_db)):
    return _get(db, analysis_id)


@router.get("/{analysis_id}/pairs", response_model=list[PairOut])
def list_pairs(analysis_id: str, db: Session = Depends(get_db),
               sort: Literal["prob", "-prob"] = "prob", flagged: bool | None = None,
               archive: bool = False, limit: int = Query(200, le=5000), offset: int = 0):
    _get(db, analysis_id)
    q = select(PairResult).where(PairResult.analysis_id == analysis_id, PairResult.archive == archive)
    if flagged is not None:
        q = q.where(PairResult.flagged == flagged)
    q = q.order_by(PairResult.probability.desc() if sort == "prob" else PairResult.probability.asc())
    pairs = list(db.scalars(q.offset(offset).limit(limit)))
    latest = {}
    if pairs:
        rows = db.execute(select(Decision.pair_id, Decision.decision).where(
            Decision.pair_id.in_([p.id for p in pairs])).order_by(Decision.created))
        latest = {pid: d for pid, d in rows}
    return [PairOut.model_validate(p).model_copy(update={"decision": latest.get(p.id)}) for p in pairs]


@router.get("/{analysis_id}/histogram")
def histogram(analysis_id: str, bins: int = Query(20, ge=2, le=100), db: Session = Depends(get_db)):
    _get(db, analysis_id)
    probs = list(db.scalars(select(PairResult.probability).where(PairResult.analysis_id == analysis_id,
                                                                  PairResult.archive.is_(False))))
    counts = [0] * bins
    for p in probs:
        counts[min(bins - 1, int(p * bins))] += 1
    return {"bins": [{"lo": i / bins, "hi": (i + 1) / bins, "count": c} for i, c in enumerate(counts)]}


@router.get("/{analysis_id}/clusters", response_model=list[ClusterOut])
def list_clusters(analysis_id: str, db: Session = Depends(get_db)):
    _get(db, analysis_id)
    return list(db.scalars(select(ClusterRow).where(ClusterRow.analysis_id == analysis_id).order_by(ClusterRow.number)))


@router.get("/{analysis_id}/submissions", response_model=list[SubmissionOut])
def list_submissions(analysis_id: str, db: Session = Depends(get_db)):
    _get(db, analysis_id)
    return list(db.scalars(select(SubmissionRow).where(SubmissionRow.analysis_id == analysis_id).order_by(SubmissionRow.name)))


def _report_file(request: Request, analysis_id: str, path: str):
    root = (analysis_dir(request.app.state.settings, analysis_id) / "report").resolve()
    target = (root / (path or "index.html")).resolve()
    if root not in target.parents and target != root or not target.is_file():
        raise HTTPException(404, "not found")
    return FileResponse(target)


@router.get("/{analysis_id}/report/{path:path}")
def report_file(analysis_id: str, path: str, request: Request, db: Session = Depends(get_db)):
    """The static HTML report and results.json produced by the pipeline."""
    _get(db, analysis_id)
    return _report_file(request, analysis_id, path)


@router.post("/{analysis_id}/report-link")
def report_link(analysis_id: str, request: Request, db: Session = Depends(get_db)):
    """A link to the HTML report that works without a token for one hour (for opening in a new tab)."""
    _get(db, analysis_id)
    signed = sign_report_link(request.app.state.settings, analysis_id)
    return {"path": f"/analyses/{analysis_id}/shared/{signed}/index.html"}


@public_router.get("/{analysis_id}/shared/{signed}/{path:path}", include_in_schema=False)
def shared_report_file(analysis_id: str, signed: str, path: str, request: Request):
    if not verify_report_link(request.app.state.settings, analysis_id, signed):
        raise HTTPException(403, "report link invalid or expired; open the report again from the dashboard")
    return _report_file(request, analysis_id, path)


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: str, request: Request, db: Session = Depends(get_db)):
    """Deletes the analysis, its uploaded code, results and decisions (report §Privacy: retention)."""
    analysis = _get(db, analysis_id)
    db.delete(analysis)
    db.commit()
    shutil.rmtree(analysis_dir(request.app.state.settings, analysis_id), ignore_errors=True)


@router.get("/{analysis_id}/stats")
def stats(analysis_id: str, db: Session = Depends(get_db)):
    _get(db, analysis_id)
    total = db.scalar(select(func.count()).select_from(PairResult).where(PairResult.analysis_id == analysis_id))
    return {"pairs": total}
