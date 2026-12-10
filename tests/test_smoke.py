import importlib

import codeplag
from codeplag.config import Config
from codeplag.types import EXTENSIONS, Language

SUBPACKAGES = [
    "preprocess", "lexical", "structural", "semantic", "fusion",
    "cluster", "report", "obfuscate", "eval",
]


def test_version():
    assert codeplag.__version__


def test_subpackages_import():
    for name in SUBPACKAGES:
        importlib.import_module(f"codeplag.{name}")


def test_default_config_matches_report():
    cfg = Config()
    assert 15 <= cfg.lexical.k <= 25
    assert 4 <= cfg.lexical.w <= 8
    assert cfg.semantic.temperature == 0.05


def test_extension_map():
    assert EXTENSIONS[".java"] is Language.JAVA
