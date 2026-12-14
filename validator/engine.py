from __future__ import annotations

import re
from pathlib import Path

import yaml

from .models import PrototypeConfig, ValidationResult
from .rules import RULES, compute_mass

DEFAULT_CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.yaml"


class _StrictBoolLoader(yaml.SafeLoader):
    """SafeLoader that only treats true/false as booleans.

    YAML 1.1 turns NO, yes, on, off into booleans, so the market code for
    Norway ('NO') would silently become False.
    """


_StrictBoolLoader.yaml_implicit_resolvers = {
    key: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:bool"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_StrictBoolLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def load_yaml(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = yaml.load(fh, Loader=_StrictBoolLoader)  # noqa: S506 - SafeLoader subclass
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping at top level")
    return data


def load_catalog(path: str | Path = DEFAULT_CATALOG) -> dict:
    return load_yaml(path)


def validate(config: PrototypeConfig, catalog: dict, source: str = "<memory>") -> ValidationResult:
    result = ValidationResult(config=config, source=source)
    for _name, fn in RULES:
        result.findings.extend(fn(config, catalog))
    result.computed_mass_kg = compute_mass(config, catalog)
    return result


def validate_file(path: str | Path, catalog: dict) -> ValidationResult:
    config = PrototypeConfig.from_dict(load_yaml(path))
    return validate(config, catalog, source=str(path))
