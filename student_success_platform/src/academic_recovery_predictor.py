"""
Re-exports AcademicRecoveryPredictor from workspace root cleanly without sys.path shadowing.
"""

import importlib.util
from pathlib import Path

_ROOT_MODULE_PATH = Path(__file__).resolve().parent.parent.parent / "academic_recovery_predictor.py"
_SPEC = importlib.util.spec_from_file_location("_root_academic_recovery_predictor", str(_ROOT_MODULE_PATH))
assert _SPEC and _SPEC.loader, f"Missing module at {_ROOT_MODULE_PATH}"
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

AcademicRecoveryPredictor = _MOD.AcademicRecoveryPredictor

__all__ = ["AcademicRecoveryPredictor"]
