"""Report figures as standalone SVG from experiments/results/*.csv (no plotting library needed).

    .venv/bin/python scripts/make_figures.py        # -> experiments/results/figures/*.svg
"""

from __future__ import annotations

import csv
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "experiments" / "results"
OUT = RES / "figures"
COLOURS = ["#2563eb", "#f97316", "#16a34a", "#9333ea", "#64748b"]
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def read(name: str) -> list[dict]:
    with (RES / name).open() as f:
        return list(csv.DictReader(f))


def svg(width: int, height: int, body: list[str]) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" {FONT} font-size="12">\n'
            f'<rect width="100%" height="100%" fill="white"/>\n' + "\n".join(body) + "\n</svg>\n")


def grouped_bars(title: str, groups: list[str], series: dict[str, list[float]], ymin: float, path: Path,
                 ylabel: str, rotate: bool = False) -> None:
    W, H, L, R, T, B = (900, 470, 60, 20, 40, 200) if rotate else (760, 360, 60, 20, 40, 90)
    pw, ph = W - L - R, H - T - B
    n = len(series)
    gw = pw / len(groups)
    bw = gw * 0.8 / n
    y = lambda v: T + ph * (1 - (max(v, ymin) - ymin) / (1 - ymin))
    body = [f'<text x="{W / 2}" y="22" text-anchor="middle" font-size="15" font-weight="bold">{escape(title)}</text>']
    for k in range(6):
        v = ymin + (1 - ymin) * k / 5
        body.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e2e8f0"/>'
                    f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.2f}</text>')
    body.append(f'<text transform="translate(16,{T + ph / 2}) rotate(-90)" text-anchor="middle">{escape(ylabel)}</text>')
    for gi, g in enumerate(groups):
        x0 = L + gi * gw + gw * 0.1
        for si, (name, vals) in enumerate(series.items()):
            v = vals[gi]
            body.append(f'<rect x="{x0 + si * bw:.1f}" y="{y(v):.1f}" width="{bw - 1:.1f}" height="{T + ph - y(v):.1f}" '
                        f'fill="{COLOURS[si % len(COLOURS)]}"><title>{escape(name)} {escape(g)}: {v:.3f}</title></rect>')
        cx = L + gi * gw + gw / 2
        if rotate:
            body.append(f'<text transform="translate({cx:.1f},{T + ph + 12}) rotate(-35)" text-anchor="end">{escape(g)}</text>')
        else:
            body.append(f'<text x="{cx:.1f}" y="{T + ph + 16}" text-anchor="middle">{escape(g)}</text>')
    for si, name in enumerate(series):
        lx = L + si * min(220, pw / n)
        body.append(f'<rect x="{lx}" y="{H - 30}" width="12" height="12" fill="{COLOURS[si % len(COLOURS)]}"/>'
                    f'<text x="{lx + 16}" y="{H - 20}">{escape(name)}</text>')
    path.write_text(svg(W, H, body))


def reliability(path: Path) -> None:
    rows = [r for r in read("calibration_reliability.csv") if r["split"] == "test" and int(r["count"]) > 0]
    W, H, L, T, S = 420, 440, 60, 40, 320
    x = lambda v: L + S * v
    y = lambda v: T + S * (1 - v)
    body = [f'<text x="{W / 2}" y="22" text-anchor="middle" font-size="15" font-weight="bold">Reliability (test split)</text>',
            f'<rect x="{L}" y="{T}" width="{S}" height="{S}" fill="none" stroke="#94a3b8"/>',
            f'<line x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}" stroke="#94a3b8" stroke-dasharray="4 3"/>']
    for k in range(6):
        v = k / 5
        body.append(f'<text x="{x(v)}" y="{T + S + 16}" text-anchor="middle">{v:.1f}</text>'
                    f'<text x="{L - 6}" y="{y(v) + 4}" text-anchor="end">{v:.1f}</text>')
    pts = " ".join(f"{x(float(r['mean_prob'])):.1f},{y(float(r['positive_rate'])):.1f}" for r in rows)
    body.append(f'<polyline points="{pts}" fill="none" stroke="{COLOURS[0]}" stroke-width="2"/>')
    for r in rows:
        rad = 3 + min(9, int(r["count"]) ** 0.5 / 3)
        body.append(f'<circle cx="{x(float(r["mean_prob"])):.1f}" cy="{y(float(r["positive_rate"])):.1f}" r="{rad:.1f}" '
                    f'fill="{COLOURS[0]}" fill-opacity="0.6"><title>{r["count"]} pairs</title></circle>')
    body.append(f'<text x="{L + S / 2}" y="{H - 40}" text-anchor="middle">predicted probability (bin mean; dot size = pairs)</text>'
                f'<text transform="translate(16,{T + S / 2}) rotate(-90)" text-anchor="middle">observed plagiarism rate</text>')
    path.write_text(svg(W, H, body))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rob = read("exp2_robustness.csv")
    labels = {"hybrid fusion (ours)": "hybrid fusion", "score average": "score average",
              "winnowing (lex_jaccard_idf)": "winnowing only", "JPlag 6.3 (tool)": "JPlag 6.3", "Dolos 2.10 (tool)": "Dolos 2.10"}
    present = {r["system"] for r in rob}
    if not {"JPlag 6.3 (tool)", "Dolos 2.10 (tool)"} & present:  # published tools not run
        labels = {"fusion without semantic": "fusion w/o semantic", **labels}
    systems = [s for s in labels if s in present]

    def recall(gtype: str, groups: list[str]) -> dict[str, list[float]]:
        idx = {(r["system"], r["group"]): float(r["recall_at_1pct_fpr"]) for r in rob if r["group_type"] == gtype}
        return {labels[s]: [idx[(s, g)] for g in groups] for s in systems}

    ts = [f"T{i}" for i in range(1, 11)]
    grouped_bars("Recall at 1% FPR per obfuscation transform", ts, recall("transform", ts), 0.0,
                 OUT / "robustness_transforms.svg", "recall")
    ns = ["1", "2", "3", "4", "5"]
    grouped_bars("Recall at 1% FPR vs number of composed transforms", ns, recall("n_transforms", ns), 0.0,
                 OUT / "robustness_composition.svg", "recall")
    ls = [f"L{i}" for i in range(1, 7)]
    grouped_bars("IR-Plag: recall at 1% FPR per plagiarism level", ls, recall("irplag_level", ls), 0.0,
                 OUT / "robustness_irplag_levels.svg", "recall")
    abl = read("exp4_ablation.csv")
    grouped_bars("Ablation (test split)", [r["variant"].replace(" (no contrastive fine-tuning)", "").replace(" (+size, language)", "")
                                           .replace("pre-trained encoder", "pre-trained enc.") for r in abl],
                 {"F1": [float(r["f1"]) for r in abl], "recall @ 1% FPR": [float(r["recall_at_1pct_fpr"]) for r in abl]},
                 0.8, OUT / "ablation.svg", "score", rotate=True)
    reliability(OUT / "reliability.svg")
    print("\n".join(str(p) for p in sorted(OUT.glob("*.svg"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
