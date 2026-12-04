"""Pytest delegate for Part 2 CV-selection & calibration tests (`P1-15`)."""

import sys
import pytest


if __name__ == "__main__":
    sys.exit(pytest.main(["tests/test_ml_pipeline_parts1_to_3.py", "-k", "part2", "-v"]))
