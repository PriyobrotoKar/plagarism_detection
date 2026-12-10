"""Evidence reports: JSON schema (single source for CLI, API, UI) and offline side-by-side HTML."""

from .builder import build_report, pair_report, submission_info
from .html import write_html
from .schema import DISCLAIMER, ClusterReport, PairReport, Region, Report, SubmissionInfo

__all__ = ["DISCLAIMER", "ClusterReport", "PairReport", "Region", "Report", "SubmissionInfo", "build_report",
           "pair_report", "submission_info", "write_html"]
