"""Compatibility entry point; trains/evaluates the shared paper-method bundle."""
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))
from nilm_paper.train import main

if __name__ == "__main__":
    main()
