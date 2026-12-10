"""JSON report schema: the single source for the CLI, the API and the dashboard."""

from __future__ import annotations

from pydantic import BaseModel, Field

DISCLAIMER = ("A high similarity score is evidence for review, not proof of plagiarism. Independent "
              "solutions to tightly specified problems can be similar, and every flagged pair must be "
              "examined by an instructor before any action is taken.")
REPORT_VERSION = 1

Span = tuple[int, int, int]  # (file_index, first_line, last_line), lines 1-based inclusive


class FileInfo(BaseModel):
    name: str
    lines: int


class SubmissionInfo(BaseModel):
    id: str
    language: str
    files: list[FileInfo]
    tokens: int
    trivial: bool = False
    template_fraction_removed: float = 0.0


class Region(BaseModel):
    """One matching region in both submissions (a GST tile, a shared AST subtree or a function pair)."""
    kind: str  # gst | ast | semantic
    a: list[Span]
    b: list[Span]
    size: float  # tokens for gst, subtree height for ast, cosine for semantic
    label: str = ""


class PairReport(BaseModel):
    a: str
    b: str
    probability: float
    flagged: bool
    features: dict[str, float]
    percentiles: dict[str, float] = Field(default_factory=dict)
    shap: dict[str, float] = Field(default_factory=dict)
    top_drivers: list[tuple[str, float]] = Field(default_factory=list)
    regions: list[Region] = Field(default_factory=list)
    archive: bool = False


class ClusterReport(BaseModel):
    id: int
    members: list[str]
    edges: list[tuple[str, str, float]]
    mean_probability: float
    density: float
    source: str | None = None
    source_reason: str = ""


class Report(BaseModel):
    version: int = REPORT_VERSION
    tool_version: str
    created: str
    language: str
    n_submissions: int
    n_pairs_total: int
    n_candidates: int
    threshold: float
    model: str
    calibrated: bool
    disclaimer: str = DISCLAIMER
    submissions: list[SubmissionInfo]
    pairs: list[PairReport]
    clusters: list[ClusterReport] = Field(default_factory=list)
    archive_matches: list[PairReport] = Field(default_factory=list)
    timings: dict[str, float] = Field(default_factory=dict)
    settings: dict = Field(default_factory=dict)
