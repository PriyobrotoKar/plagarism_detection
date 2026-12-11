"""Static, offline HTML report (Jinja2): an overview page and one side-by-side page per flagged pair."""

from __future__ import annotations

import html
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from codeplag.types import Submission

from .schema import PairReport, Report

TEMPLATES = Path(__file__).parent / "templates"
PALETTE = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe", "#fed7aa", "#a5f3fc", "#e9d5ff", "#d9f99d",
           "#fecaca"]
SIGNALS = [("lex_jaccard_idf", "Lexical (winnowing, IDF Jaccard)"), ("struct_gst", "Token tiling (GST)"),
           ("struct_ast_dice", "AST subtrees"), ("struct_cf_similarity", "Control flow"),
           ("sem_sim", "Semantic (encoder)")]


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    env.filters["pct"] = lambda v: "—" if v is None else f"{100 * v:.0f}%"
    env.filters["num"] = lambda v, d=2: "—" if v is None or v != v else f"{v:.{d}f}"
    env.filters["prob"] = lambda v: "—" if v is None or v != v else (">0.999" if v >= 0.9995 else f"{v:.3f}")
    return env


def _code_columns(sub: Submission, spans_by_region: list[list], side: str) -> list[dict]:
    """Files with per-line highlight colour (the first region covering a line wins) and region anchors."""
    files = []
    for fi, f in enumerate(sub.files):
        colour: dict[int, tuple[int, str]] = {}
        for ri, spans in enumerate(spans_by_region):
            for (sf, first, last) in spans:
                if sf != fi:
                    continue
                for line in range(first, last + 1):
                    colour.setdefault(line, (ri, PALETTE[ri % len(PALETTE)]))
        lines = []
        for n, text in enumerate(f.text.splitlines() or [""], 1):
            ri, c = colour.get(n, (None, None))  # type: ignore[assignment]  # None = unmatched line
            lines.append({"n": n, "html": html.escape(text.expandtabs(4)) or "&nbsp;", "colour": c, "region": ri,
                          "id": f"{side}-f{fi}-l{n}"})
        files.append({"name": f.path.as_posix(), "lines": lines, "index": fi})
    return files


def render_pair(env: Environment, report: Report, pair: PairReport, number: int, subs: dict[str, Submission]) -> str:
    shown = [r for r in pair.regions if r.kind != "ast"][:len(PALETTE)] or pair.regions[: len(PALETTE)]
    regions = [{"n": i, "kind": r.kind, "label": r.label, "colour": PALETTE[i % len(PALETTE)],
                "a": r.a, "b": r.b} for i, r in enumerate(shown)]
    max_shap = max((abs(v) for _, v in pair.top_drivers), default=1.0) or 1.0
    return env.get_template("pair.html").render(
        report=report, pair=pair, number=number, regions=regions, signals=SIGNALS,
        a_files=_code_columns(subs[pair.a], [r.a for r in shown], "a"),
        b_files=_code_columns(subs[pair.b], [r.b for r in shown], "b"),
        drivers=[{"name": n, "value": v, "width": 100 * abs(v) / max_shap} for n, v in pair.top_drivers])


def write_html(report: Report, subs: dict[str, Submission], out_dir: str | Path, max_pages: int = 200) -> Path:
    """Writes index.html and pairs/<n>.html for the flagged pairs (and top pairs, up to max_pages)."""
    out = Path(out_dir)
    (out / "pairs").mkdir(parents=True, exist_ok=True)
    env = _env()
    detailed = [p for p in report.pairs if p.regions or p.flagged][:max_pages]
    pages = {}
    for i, pair in enumerate(detailed, 1):
        (out / "pairs" / f"{i}.html").write_text(render_pair(env, report, pair, i, subs), encoding="utf-8")
        pages[(pair.a, pair.b)] = f"pairs/{i}.html"
    bins = [0] * 10
    for p in report.pairs:
        bins[min(9, int(p.probability * 10))] += 1
    peak = max(bins) or 1
    (out / "index.html").write_text(env.get_template("index.html").render(
        report=report, pages=pages, flagged=[p for p in report.pairs if p.flagged],
        histogram=[{"lo": i / 10, "count": c, "height": 100 * c / peak} for i, c in enumerate(bins)]),
        encoding="utf-8")
    return out / "index.html"
