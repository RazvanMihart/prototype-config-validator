import copy
from pathlib import Path

import pytest

from validator.engine import load_catalog
from validator.models import PrototypeConfig

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def catalog():
    return load_catalog()


@pytest.fixture
def base_config_dict():
    """A known-good configuration; tests copy it and break one thing at a time."""
    return copy.deepcopy({
        "proto_id": "T-001",
        "project": "PX",
        "market": "FR",
        "engine": "E15T",
        "gearbox": "DCT7",
        "ecus": {"ECM": "4.2.0", "BCM": "7.1.0"},
        "options": ["ECALL", "ISA", "FCAM"],
        "test_payload_kg": 0,
    })


@pytest.fixture
def make_config(base_config_dict):
    def _make(**overrides):
        data = {**base_config_dict, **overrides}
        return PrototypeConfig.from_dict(data)
    return _make


@pytest.fixture
def examples_dir():
    return ROOT / "examples" / "configs"
