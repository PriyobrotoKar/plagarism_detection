"""Stage 01: Tree-sitter parsing, comment/layout removal, token abstraction, template removal.

Typical use::

    subs = load_submissions("submissions.zip", lang="java")
    tpl = load_template("starter/", lang="java")
    cohort = preprocess_cohort(subs, template=tpl)
"""

from __future__ import annotations

from dataclasses import dataclass

from codeplag.config import PreprocessConfig
from codeplag.types import NormalisedSubmission, Submission

from .loader import load_submissions, load_template
from .normalise import normalise, normalise_text
from .template import remove_template, template_kgrams


@dataclass
class Cohort:
    submissions: list[NormalisedSubmission]
    template: NormalisedSubmission | None = None

    @property
    def comparable(self) -> list[NormalisedSubmission]:
        """Submissions that go on to the comparison stages (trivial ones are reported separately)."""
        return [s for s in self.submissions if not s.trivial]

    @property
    def trivial(self) -> list[NormalisedSubmission]:
        return [s for s in self.submissions if s.trivial]


def preprocess_cohort(
    submissions: list[Submission],
    template: Submission | None = None,
    config: PreprocessConfig | None = None,
) -> Cohort:
    config = config or PreprocessConfig()
    template_norm = normalise(template) if template is not None else None
    kgrams = template_kgrams(template_norm, config.template_k) if template_norm else set()

    result = []
    for sub in submissions:
        norm = normalise(sub)
        remove_template(norm, kgrams, config.template_k)
        norm.trivial = len(norm.tokens) < config.min_tokens
        result.append(norm)
    return Cohort(submissions=result, template=template_norm)


__all__ = [
    "Cohort",
    "load_submissions",
    "load_template",
    "normalise",
    "normalise_text",
    "preprocess_cohort",
    "remove_template",
    "template_kgrams",
]
