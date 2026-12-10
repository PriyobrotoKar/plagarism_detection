"""Registry of obfuscation transforms T1-T10 (T11, LLM paraphrase, is separate: it needs an API)."""

from codeplag.types import Language

from ..base import ALL_LANGUAGES, Transform
from .control import t8_loops, t9_conditionals
from .expressions import t10_expressions
from .formatting import t1_format
from .insert import t6_dead_code
from .literals import t3_literals
from .rename import t2_rename
from .reorder import t4_reorder_statements, t5_reorder_functions
from .split import t7_split_functions

TRANSFORMS: dict[str, Transform] = {
    t.id: t
    for t in [
        Transform("T1", "Reformat / change comments", 1, ALL_LANGUAGES, t1_format),
        Transform("T2", "Rename identifiers", 2, ALL_LANGUAGES, t2_rename),
        Transform("T3", "Change literals and types", 2, ALL_LANGUAGES, t3_literals),
        Transform("T4", "Reorder independent statements", 3, ALL_LANGUAGES, t4_reorder_statements),
        Transform("T5", "Reorder functions / methods", 3, ALL_LANGUAGES, t5_reorder_functions),
        Transform("T6", "Insert dead or redundant code", 3, ALL_LANGUAGES, t6_dead_code),
        Transform("T7", "Split functions", 3, ALL_LANGUAGES, t7_split_functions),
        Transform("T8", "Replace loop construct", 4, ALL_LANGUAGES, t8_loops),
        Transform("T9", "Replace conditional construct", 4, ALL_LANGUAGES, t9_conditionals),
        Transform("T10", "Equivalent expressions", 4, ALL_LANGUAGES, t10_expressions),
    ]
}

__all__ = ["TRANSFORMS", "Language"]
