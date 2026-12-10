"""codeplag: hybrid multi-stage source-code plagiarism detection.

Pipeline: preprocess -> lexical (candidates) -> structural + semantic -> fusion -> cluster/report.
"""

import os as _os
import sys as _sys

# On macOS the PyTorch wheel bundles its own OpenMP runtime and XGBoost loads Homebrew's. With both in one
# process (the pipeline: encoder + fusion model) multi-threaded OpenMP deadlocks or segfaults, whichever
# loads first. One OpenMP thread avoids it; the encoder runs on the GPU (MPS) there anyway. Set
# OMP_NUM_THREADS yourself to override. Linux wheels share libgomp and are unaffected.
if _sys.platform == "darwin":
    _os.environ.setdefault("OMP_NUM_THREADS", "1")

__version__ = "0.1.0"
