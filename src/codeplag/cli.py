"""Command-line interface: `codeplag analyze submissions.zip --lang java --template starter/ --out report/`."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from codeplag import __version__

app = typer.Typer(help="Hybrid source-code plagiarism detector.", no_args_is_help=True)


@app.command()
def version() -> None:
    """Print the codeplag version."""
    typer.echo(__version__)


@app.command()
def analyze(
    submissions: Path = typer.Argument(..., help="ZIP or directory of submissions"),
    lang: Optional[str] = typer.Option(None, help="c | cpp | java | python (auto-detect if omitted)"),
    template: Optional[Path] = typer.Option(None, help="Instructor template code to ignore"),
    archive: Optional[Path] = typer.Option(None, help="Archive of past submissions to compare against"),
    out: Path = typer.Option(Path("report"), help="Output directory"),
) -> None:
    """Analyse a cohort of submissions (implemented in Stage 08)."""
    raise typer.Exit(code=_not_implemented("analyze"))


@app.command()
def compare(a: Path, b: Path) -> None:
    """Compare two files and print per-signal scores (implemented in Stage 08)."""
    raise typer.Exit(code=_not_implemented("compare"))


def _not_implemented(name: str) -> int:
    typer.echo(f"`codeplag {name}` is not implemented yet; see stages/08_pipeline_and_cli.md", err=True)
    return 2


if __name__ == "__main__":
    app()
