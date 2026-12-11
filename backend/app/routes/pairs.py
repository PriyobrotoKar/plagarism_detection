from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from codeplag.report import DISCLAIMER

from ..auth import require_instructor
from ..models import Analysis, Decision, PairResult, SubmissionRow
from ..schemas import DecisionIn, DecisionOut, PairDetail
from .deps import get_db

router = APIRouter(tags=["pairs"])


def _files(db: Session, analysis_id: str, name: str):
    row = db.scalar(select(SubmissionRow).where(SubmissionRow.analysis_id == analysis_id, SubmissionRow.name == name))
    return row.files if row else None


@router.get("/pairs/{pair_id}", response_model=PairDetail, dependencies=[Depends(require_instructor)])
def get_pair(pair_id: int, db: Session = Depends(get_db)):
    """Full evidence: scores, percentiles, SHAP, matching regions, both submissions' code, decisions."""
    pair = db.get(PairResult, pair_id)
    if pair is None:
        raise HTTPException(404, "pair not found")
    analysis = db.get(Analysis, pair.analysis_id)
    assert analysis is not None  # foreign key
    return PairDetail(
        id=pair.id, a=pair.a, b=pair.b, probability=pair.probability, flagged=pair.flagged, archive=pair.archive,
        features=pair.features, decision=pair.decisions[-1].decision if pair.decisions else None,
        analysis_id=pair.analysis_id, evidence=pair.evidence,
        decisions=[DecisionOut.model_validate(d) for d in pair.decisions],
        a_files=_files(db, pair.analysis_id, pair.a), b_files=None if pair.archive else _files(db, pair.analysis_id, pair.b),
        threshold=analysis.threshold, calibrated=analysis.model not in (None, "heuristic"), disclaimer=DISCLAIMER)


@router.post("/pairs/{pair_id}/decision", response_model=DecisionOut, status_code=201)
def decide(pair_id: int, body: DecisionIn, db: Session = Depends(get_db),
           instructor: str = Depends(require_instructor)):
    """Record confirm / dismiss. Decisions are kept as labels for retraining the fusion model."""
    if db.get(PairResult, pair_id) is None:
        raise HTTPException(404, "pair not found")
    decision = Decision(pair_id=pair_id, decision=body.decision, note=body.note, instructor=instructor)
    db.add(decision)
    db.commit()
    return decision


@router.get("/decisions/export", response_class=PlainTextResponse, dependencies=[Depends(require_instructor)])
def export_decisions(db: Session = Depends(get_db)):
    """JSON lines of decided pairs with their features (latest decision per pair): retraining data."""
    rows = db.execute(select(Decision, PairResult).join(PairResult, Decision.pair_id == PairResult.id)
                      .order_by(Decision.created)).all()
    latest = {}
    for d, p in rows:
        latest[p.id] = {"analysis_id": p.analysis_id, "a": p.a, "b": p.b, "label": int(d.decision == "confirmed"),
                        "decision": d.decision, "features": p.features, "decided": d.created.isoformat()}
    return "\n".join(json.dumps(v) for v in latest.values()) + ("\n" if latest else "")
