"""Obfuscation toolkit (T1-T10) for dataset generation and robustness tests (report §Synthetic Obfuscation).

    variant = obfuscate(source, "java", random.Random(0))       # 1-5 random transforms
    result = verify(source, variant.source, "java")              # differential testing
"""

from .base import Edit, Source, Transform, apply_edits
from .compose import Variant, generate_variants, obfuscate
from .transforms import TRANSFORMS
from .verify import Outcome, Verification, generate_inputs, verify

__all__ = [
    "TRANSFORMS",
    "Edit",
    "Outcome",
    "Source",
    "Transform",
    "Variant",
    "Verification",
    "apply_edits",
    "generate_inputs",
    "generate_variants",
    "obfuscate",
    "verify",
]
