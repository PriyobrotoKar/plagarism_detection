from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict

# SQLite drops the time zone; every stored time is UTC, so say so in the API output.
UtcDatetime = Annotated[dt.datetime, AfterValidator(lambda v: v if v.tzinfo else v.replace(tzinfo=dt.UTC))]


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CourseIn(BaseModel):
    name: str


class CourseOut(Orm):
    id: str
    name: str
    created: UtcDatetime


class AssignmentIn(BaseModel):
    name: str
    language: str | None = None


class AssignmentOut(Orm):
    id: str
    course_id: str
    name: str
    language: str | None
    created: UtcDatetime


class AnalysisOut(Orm):
    id: str
    assignment_id: str | None
    name: str
    status: str
    progress: float
    message: str
    language: str | None
    settings: dict
    created: UtcDatetime
    finished: UtcDatetime | None
    n_submissions: int
    n_candidates: int
    n_flagged: int
    threshold: float | None
    model: str | None
    timings: dict


class DecisionIn(BaseModel):
    decision: Literal["confirmed", "dismissed"]
    note: str = ""


class DecisionOut(Orm):
    id: int
    decision: str
    note: str
    instructor: str
    created: UtcDatetime


class PairOut(Orm):
    id: int
    a: str
    b: str
    probability: float
    flagged: bool
    archive: bool
    features: dict
    decision: str | None = None


class FileOut(BaseModel):
    name: str
    text: str


class PairDetail(PairOut):
    analysis_id: str
    evidence: dict
    decisions: list[DecisionOut]
    a_files: list[FileOut] | None
    b_files: list[FileOut] | None
    threshold: float | None
    calibrated: bool
    disclaimer: str


class ClusterOut(Orm):
    id: int
    number: int
    members: list[str]
    edges: list
    mean_probability: float
    density: float
    source: str | None
    source_reason: str


class SubmissionOut(Orm):
    id: int
    name: str
    language: str
    tokens: int
    trivial: bool
