"""Database models: Course > Assignment > Analysis > (Submission, PairResult, Cluster); Decision per pair."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _id() -> str:
    return uuid.uuid4().hex[:16]


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[str] = mapped_column(String(16), primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(200))
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    assignments: Mapped[list[Assignment]] = relationship(back_populates="course", cascade="all, delete-orphan")


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[str] = mapped_column(String(16), primary_key=True, default=_id)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    course: Mapped[Course] = relationship(back_populates="assignments")
    analyses: Mapped[list[Analysis]] = relationship(back_populates="assignment")


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(16), primary_key=True, default=_id)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("assignments.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued | running | done | failed
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    n_submissions: Mapped[int] = mapped_column(Integer, default=0)
    n_candidates: Mapped[int] = mapped_column(Integer, default=0)
    n_flagged: Mapped[int] = mapped_column(Integer, default=0)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    model: Mapped[str | None] = mapped_column(String(32), nullable=True)
    timings: Mapped[dict] = mapped_column(JSON, default=dict)
    assignment: Mapped[Assignment | None] = relationship(back_populates="analyses")
    submissions: Mapped[list[SubmissionRow]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    pairs: Mapped[list[PairResult]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    clusters: Mapped[list[ClusterRow]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class SubmissionRow(Base):
    __tablename__ = "submissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300))
    language: Mapped[str] = mapped_column(String(10))
    files: Mapped[list] = mapped_column(JSON, default=list)  # [{"name": ..., "text": ...}]
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    trivial: Mapped[bool] = mapped_column(Boolean, default=False)


class PairResult(Base):
    __tablename__ = "pairs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    a: Mapped[str] = mapped_column(String(300))
    b: Mapped[str] = mapped_column(String(300))
    probability: Mapped[float] = mapped_column(Float, index=True)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    archive: Mapped[bool] = mapped_column(Boolean, default=False)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)  # PairReport (percentiles, shap, regions)
    decisions: Mapped[list[Decision]] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                     order_by="Decision.created")


class ClusterRow(Base):
    __tablename__ = "clusters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    members: Mapped[list] = mapped_column(JSON)
    edges: Mapped[list] = mapped_column(JSON)
    mean_probability: Mapped[float] = mapped_column(Float)
    density: Mapped[float] = mapped_column(Float)
    source: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_reason: Mapped[str] = mapped_column(Text, default="")


class Decision(Base):
    """An instructor's verdict on a pair: a future training label (report §Feedback loop)."""
    __tablename__ = "decisions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pair_id: Mapped[int] = mapped_column(ForeignKey("pairs.id", ondelete="CASCADE"), index=True)
    decision: Mapped[str] = mapped_column(String(16))  # confirmed | dismissed
    note: Mapped[str] = mapped_column(Text, default="")
    instructor: Mapped[str] = mapped_column(String(100), default="")
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
