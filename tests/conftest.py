import importlib.util
from pathlib import Path

import pytest

FUNCTIONS_DIR = Path(__file__).resolve().parents[1] / "src" / "pipeline" / "functions"

def load_function(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_main", FUNCTIONS_DIR / name / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def extract_fn():
    return load_function("extract")

@pytest.fixture
def transform_fn():
    return load_function("transform")

@pytest.fixture
def load_fn():
    return load_function("load")