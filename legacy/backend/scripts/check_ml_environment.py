"""Fail with actionable package diagnostics before model import/training."""
import importlib
import sys

REQUIRED = ("numpy", "pandas", "sklearn", "xgboost", "hmmlearn", "torch", "joblib")
failed = False
print(f"Python: {sys.version}")
for name in REQUIRED:
    try:
        mod = importlib.import_module(name)
        print(f"{name}: {getattr(mod, '__version__', 'imported')} ({getattr(mod, '__file__', 'namespace')})")
    except Exception as exc:
        failed = True
        print(f"{name}: IMPORT FAILED: {type(exc).__name__}: {exc}")
if failed:
    raise SystemExit("ML environment incomplete. Create a clean Python 3.12 venv and install backend/requirements.txt.")
