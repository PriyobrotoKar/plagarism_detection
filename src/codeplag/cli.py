"""Command-line interface.

    codeplag analyze submissions.zip --lang java --template starter/ --archive archive.idx --out report/
    codeplag compare a.py b.py
    codeplag index-archive last_year.zip --out archive.idx
    codeplag obfuscate solution.c --transforms T2,T8 --seed 3
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

import typer

from codeplag import __version__
from codeplag.fusion.explain import top_contributions

app = typer.Typer(help="Hybrid source-code plagiarism detector.", no_args_is_help=True, add_completion=False)


def _language_of(path: Path, lang: str | None):
    from codeplag.types import EXTENSIONS, Language

    if lang:
        return Language(lang)
    if path.suffix.lower() not in EXTENSIONS:
        _log(f"{path}: unknown extension; pass --lang")
        raise typer.Exit(1)
    return EXTENSIONS[path.suffix.lower()]


def _log(msg: str) -> None:
    typer.echo(f"[codeplag] {msg}", err=True)


@app.command()
def version() -> None:
    """Print the codeplag version."""
    typer.echo(__version__)


@app.command()
def analyze(
    submissions: Path = typer.Argument(..., help="ZIP or directory of submissions (flat or folder per student)"),
    lang: str | None = typer.Option(None, help="c | cpp | java | python (auto-detect if omitted)"),
    template: Path | None = typer.Option(None, help="Instructor template code to ignore"),
    archive: Path | None = typer.Option(None, help="Archive index (from `codeplag index-archive`)"),
    out: Path = typer.Option(Path("report"), help="Output directory"),
    semantic: bool = typer.Option(True, "--semantic/--no-semantic", help="Run the encoder (slower on CPU)"),
    encoder: str | None = typer.Option(None, help="Encoder path or Hugging Face id (default: fine-tuned if present)"),
    fusion: Path | None = typer.Option(None, help="Fusion model directory (default: models/fusion)"),
    cache: Path | None = typer.Option(None, help="Embedding cache file (.npz) reused across runs"),
    html: bool = typer.Option(True, "--html/--no-html"),
) -> None:
    """Analyse a cohort and write results.json plus an HTML evidence report."""
    from codeplag.lexical.lsh import ArchiveIndex
    from codeplag.pipeline import DEFAULT_FUSION, Pipeline
    from codeplag.preprocess import load_submissions, load_template

    subs = load_submissions(submissions, lang)
    if not subs:
        _log("no submissions found")
        raise typer.Exit(1)
    _log(f"{len(subs)} submissions ({', '.join(sorted({s.language.value for s in subs}))})")
    tpl = load_template(template, lang or subs[0].language.value) if template else None
    arc = ArchiveIndex.load(archive) if archive else None
    pipeline = Pipeline(semantic=semantic, encoder_path=encoder, fusion_dir=fusion or DEFAULT_FUSION,
                        embedding_cache=cache, log=_log)
    if pipeline.model.kind == "heuristic":
        _log("no trained fusion model found: using the heuristic score average (uncalibrated)")
    result = pipeline.run(subs, template=tpl, archive=arc)
    result.write(out, html=html)
    flagged = [p for p in result.report.pairs if p.flagged]
    typer.echo(f"{len(flagged)} flagged pairs, {len(result.clusters)} groups -> {out / 'index.html' if html else out / 'results.json'}")
    for p in flagged[:10]:
        typer.echo(f"  {p.probability:.3f}  {p.a} <-> {p.b}")


@app.command()
def compare(
    a: Path, b: Path,
    lang: str | None = typer.Option(None),
    semantic: bool = typer.Option(True, "--semantic/--no-semantic"),
    encoder: str | None = typer.Option(None),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Compare two files (or folders) and print every signal, the probability and the top SHAP drivers."""
    from codeplag.config import Config
    from codeplag.fusion import add_context_features, load_model
    from codeplag.lexical.candidates import compare_pair
    from codeplag.pipeline import DEFAULT_FUSION, Pipeline
    from codeplag.preprocess import load_submissions, preprocess_cohort
    from codeplag.structural import score as structural
    from codeplag.types import PairScore

    subs = []
    for path in (a, b):
        if path.is_dir():
            loaded = load_submissions(path, lang)
            if len(loaded) != 1:
                _log(f"{path}: expected one submission, found {len(loaded)}")
                raise typer.Exit(1)
            loaded[0].id = path.name
            subs += loaded
        else:
            from codeplag.types import SourceFile, Submission

            language = _language_of(path, lang)
            subs.append(Submission(path.name if a.name != b.name else str(path), language,
                                   [SourceFile(Path(path.name), path.read_text(encoding="utf-8", errors="replace"))]))
    cfg = Config()
    cohort = preprocess_cohort(subs, None, cfg.preprocess)
    na, nb = cohort.submissions
    pair = PairScore(na.submission.id, nb.submission.id, features=compare_pair(na, nb, cfg.lexical))
    pa, pb = structural.build_profile(na, cfg.structural), structural.build_profile(nb, cfg.structural)
    pair.features.update(structural.score_pair(pa, pb, cfg.structural)[0])
    if semantic:
        from codeplag.semantic import score_pair
        from codeplag.semantic.similarity import SemanticProfile, submission_chunks

        enc = Pipeline(semantic=True, encoder_path=encoder, fusion_dir=None, log=_log).encoder
        profiles = []
        for s in (na, nb):
            chunks = submission_chunks(s.submission, enc, cfg.semantic)
            profiles.append(SemanticProfile(chunks, enc.embed([c.text for c in chunks])))
        feats, pair.chunk_matches = score_pair(profiles[0], profiles[1])
        pair.features.update(feats)
    add_context_features({s.submission.id: s for s in (na, nb)}, [pair])
    model = load_model(DEFAULT_FUSION)
    prob = float(model.predict_proba([pair.features])[0])
    shap = model.explain([pair.features])[0]
    result: dict[str, Any] = {"a": pair.a, "b": pair.b, "probability": prob, "flagged": prob >= model.threshold,
              "model": model.kind, "features": pair.features,
              "top_drivers": top_contributions(shap),
              "function_matches": [(c.a_name, c.b_name, round(c.score, 3)) for c in pair.chunk_matches]}
    if as_json:
        typer.echo(json.dumps(result, indent=2, default=float))
        return
    typer.echo(f"{pair.a}  <->  {pair.b}")
    typer.echo(f"probability {prob:.3f} ({model.kind}{', flagged' if result['flagged'] else ''})")
    for k in ("lex_jaccard_idf", "lex_containment_ab", "lex_containment_ba", "struct_gst", "struct_ast_dice",
              "struct_cf_similarity", "sem_sim", "sem_max"):
        if k in pair.features:
            typer.echo(f"  {k:<22} {pair.features[k]:.3f}")
    if result["top_drivers"]:
        typer.echo("top drivers: " + ", ".join(f"{k} {v:+.2f}" for k, v in result["top_drivers"]))
    for fa, fb, s in result["function_matches"][:5]:
        typer.echo(f"  function {fa} ~ {fb}: {s:.3f}")


@app.command("index-archive")
def index_archive_cmd(
    submissions: Path = typer.Argument(..., help="Past cohort (ZIP or directory)"),
    out: Path = typer.Option(Path("archive.idx"), help="Archive index file (extended if it exists)"),
    lang: str | None = typer.Option(None),
    prefix: str = typer.Option("", help="Prefix for ids, e.g. '2024/'"),
) -> None:
    """Add past submissions' fingerprints to the archive index (no source code is stored)."""
    from codeplag.lexical.lsh import ArchiveIndex
    from codeplag.pipeline import index_archive
    from codeplag.preprocess import load_submissions

    existing = ArchiveIndex.load(out) if out.exists() else None
    subs = load_submissions(submissions, lang)
    index = index_archive(subs, out, existing=existing, prefix=prefix)
    typer.echo(f"archive {out}: {len(index)} documents")


@app.command()
def obfuscate(
    source: Path,
    lang: str | None = typer.Option(None),
    transforms: str | None = typer.Option(None, help="Comma-separated ids, e.g. T2,T8 (default: 1-5 random)"),
    count: int | None = typer.Option(None, help="Number of transforms to apply"),
    seed: int = typer.Option(0),
    check: bool = typer.Option(False, help="Verify behaviour by compiling and running both versions"),
) -> None:
    """Print an obfuscated variant of a program (Stage 03 toolkit)."""
    from codeplag.obfuscate import obfuscate as run
    from codeplag.obfuscate import verify
    language = _language_of(source, lang)
    text = source.read_text(encoding="utf-8")
    allowed = transforms.split(",") if transforms else None
    variant = run(text, language, random.Random(seed), n_transforms=count or (len(allowed) if allowed else None),
                  allowed=allowed)
    typer.echo(variant.source)
    _log(f"applied: {', '.join(variant.transforms) or 'none'}")
    if check:
        result = verify(text, variant.source, language)
        _log(f"verification: {result.outcome.value} {result.reason}")


def main() -> None:  # pragma: no cover
    app()


if __name__ == "__main__":
    sys.exit(app())
