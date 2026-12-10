"""Assemble the JSON report from pipeline results."""

from __future__ import annotations

import datetime as dt

from codeplag import __version__
from codeplag.cluster import Cluster
from codeplag.fusion.explain import top_contributions
from codeplag.structural.ast_hash import matching_regions
from codeplag.structural.gst import token_span_to_lines
from codeplag.types import NormalisedSubmission, PairScore

from .schema import ClusterReport, FileInfo, PairReport, Region, Report, SubmissionInfo


def submission_info(s: NormalisedSubmission) -> SubmissionInfo:
    return SubmissionInfo(id=s.submission.id, language=s.submission.language.value,
                          files=[FileInfo(name=f.path.as_posix(), lines=f.text.count("\n") + 1) for f in s.submission.files],
                          tokens=len(s.tokens), trivial=s.trivial,
                          template_fraction_removed=s.template_fraction_removed)


def pair_regions(pair: PairScore, a: NormalisedSubmission, b: NormalisedSubmission, struct_a=None, struct_b=None,
                 max_ast: int = 15) -> list[Region]:
    regions = []
    for m in sorted((m for m in pair.matches if m.source == "gst"), key=lambda m: -m.length):
        regions.append(Region(kind="gst", a=token_span_to_lines(a.tokens, m.a_start, m.length),
                              b=token_span_to_lines(b.tokens, m.b_start, m.length), size=m.length,
                              label=f"{m.length} tokens"))
    if struct_a is not None and struct_b is not None:
        for la, lb in matching_regions(struct_a.subtrees, struct_b.subtrees)[:max_ast]:
            regions.append(Region(kind="ast", a=[(la.file_index, la.first_line, la.last_line)],
                                  b=[(lb.file_index, lb.first_line, lb.last_line)], size=la.height,
                                  label=f"shared subtree, height {la.height}"))
    for c in pair.chunk_matches:
        regions.append(Region(kind="semantic", a=[(c.a_file, *c.a_lines)], b=[(c.b_file, *c.b_lines)], size=c.score,
                              label=f"{c.a_name} ~ {c.b_name} (cosine {c.score:.2f})"))
    return regions


def pair_report(pair: PairScore, threshold: float, subs: dict[str, NormalisedSubmission],
                struct_profiles: dict | None = None, archive: bool = False) -> PairReport:
    features = {k: float(v) for k, v in pair.features.items() if not k.startswith("pct_")}
    percentiles = {k[4:]: float(v) for k, v in pair.features.items() if k.startswith("pct_")}
    prob = float(pair.probability or 0.0)
    sp = struct_profiles or {}
    return PairReport(a=pair.a, b=pair.b, probability=prob, flagged=prob >= threshold, features=features,
                      percentiles=percentiles, shap=pair.shap, top_drivers=top_contributions(pair.shap),
                      regions=pair_regions(pair, subs[pair.a], subs[pair.b], sp.get(pair.a), sp.get(pair.b)),
                      archive=archive)


def build_report(subs: list[NormalisedSubmission], pairs: list[PairScore], clusters: list[Cluster], threshold: float,
                 model_kind: str, calibrated: bool, n_pairs_total: int, language: str,
                 struct_profiles: dict | None = None, archive_pairs: list[PairScore] | None = None,
                 timings: dict | None = None,
                 settings: dict | None = None, detail_limit: int = 200) -> Report:
    """Pairs are sorted by probability; evidence regions are computed for the top `detail_limit`."""
    by_id = {s.submission.id: s for s in subs}
    ordered = sorted(pairs, key=lambda p: -(p.probability or 0.0))
    reports = []
    for i, p in enumerate(ordered):
        if i < detail_limit:
            reports.append(pair_report(p, threshold, by_id, struct_profiles))
        else:
            reports.append(PairReport(a=p.a, b=p.b, probability=float(p.probability or 0.0),
                                      flagged=(p.probability or 0.0) >= threshold,
                                      features={k: float(v) for k, v in p.features.items() if not k.startswith("pct_")}))
    # The archive keeps fingerprints only, so archive matches carry scores but no code regions.
    archive_reports = [PairReport(a=p.a, b=p.b, probability=float(p.probability or 0.0),
                                  flagged=(p.probability or 0.0) >= threshold, archive=True,
                                  features={k: float(v) for k, v in p.features.items()})
                       for p in sorted(archive_pairs or [], key=lambda p: -(p.probability or 0.0))]
    return Report(
        tool_version=__version__, created=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        language=language, n_submissions=len(subs), n_pairs_total=n_pairs_total, n_candidates=len(pairs),
        threshold=threshold, model=model_kind, calibrated=calibrated,
        submissions=[submission_info(s) for s in subs], pairs=reports,
        clusters=[ClusterReport(id=c.id, members=c.members, edges=c.edges, mean_probability=c.mean_probability,
                                density=c.density, source=c.source, source_reason=c.source_reason) for c in clusters],
        archive_matches=archive_reports, timings=timings or {}, settings=settings or {})
