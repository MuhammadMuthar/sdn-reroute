"""Chunk 9 value controller, formula estimator (controllers/value.py)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from controllers.value import ValueController  # noqa: E402


class Value_formula_Controller(ValueController):
    APP_NAME = "value_formula"
    ESTIMATOR = "formula"
