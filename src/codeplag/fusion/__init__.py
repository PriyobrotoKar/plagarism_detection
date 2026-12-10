"""Score fusion: feature assembly, XGBoost, calibration, F0.5 threshold, SHAP; heuristic fallback."""

from .calibrate import Calibrator, ece, reliability
from .features import (
                       FEATURES,
                       GROUPS,
                       SCHEMA_VERSION,
                       add_context_features,
                       add_percentiles,
                       cohort_sem_mean,
                       feature_matrix,
                       size_features,
)
from .model import FusionBundle, HeuristicModel, load_model, score_average

__all__ = ["FEATURES", "GROUPS", "SCHEMA_VERSION", "Calibrator", "FusionBundle", "HeuristicModel",
           "add_context_features", "add_percentiles", "cohort_sem_mean", "ece", "feature_matrix", "load_model",
           "reliability", "score_average", "size_features"]
