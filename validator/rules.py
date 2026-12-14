"""Validation rules.

Each rule takes a PrototypeConfig and the catalog dict and returns a list of
Findings. Rules are registered with the @rule decorator and run in order.
"""
from __future__ import annotations

from collections import Counter
from typing import Callable

from .models import Finding, PrototypeConfig, Severity

RuleFn = Callable[[PrototypeConfig, dict], list[Finding]]
RULES: list[tuple[str, RuleFn]] = []

REQUIRED_FIELDS = ("proto_id", "project", "market", "engine", "gearbox")


def rule(name: str):
    def register(fn: RuleFn) -> RuleFn:
        RULES.append((name, fn))
        return fn
    return register


def parse_version(version: str) -> tuple[int, ...]:
    """'4.2.10' -> (4, 2, 10); '7.1' -> (7, 1, 0). Raises ValueError on malformed input."""
    parts = version.strip().lstrip("vV").split(".")
    if not 1 <= len(parts) <= 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"invalid version '{version}'")
    return tuple(int(p) for p in parts) + (0,) * (3 - len(parts))


def _err(name: str, msg: str) -> Finding:
    return Finding(name, Severity.ERROR, msg)


def _warn(name: str, msg: str) -> Finding:
    return Finding(name, Severity.WARNING, msg)


@rule("required_fields")
def check_required_fields(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    return [
        _err("required_fields", f"missing required field '{f}'")
        for f in REQUIRED_FIELDS
        if not getattr(cfg, f)
    ]


@rule("known_codes")
def check_known_codes(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    findings = []
    if cfg.engine and cfg.engine not in catalog["engines"]:
        findings.append(_err("known_codes", f"unknown engine '{cfg.engine}'"))
    if cfg.gearbox and cfg.gearbox not in catalog["gearboxes"]:
        findings.append(_err("known_codes", f"unknown gearbox '{cfg.gearbox}'"))
    if cfg.market and cfg.market not in catalog["markets"]:
        findings.append(_err("known_codes", f"unknown market '{cfg.market}'"))
    for opt in cfg.options:
        if opt not in catalog["options"]:
            findings.append(_err("known_codes", f"unknown option code '{opt}'"))
    return findings


@rule("duplicate_options")
def check_duplicate_options(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    return [
        _warn("duplicate_options", f"option '{opt}' listed {n} times")
        for opt, n in Counter(cfg.options).items()
        if n > 1
    ]


@rule("powertrain_compatibility")
def check_powertrain(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    gearbox = catalog["gearboxes"].get(cfg.gearbox)
    if not gearbox or cfg.engine not in catalog["engines"]:
        return []
    if cfg.engine not in gearbox["compatible_engines"]:
        return [_err(
            "powertrain_compatibility",
            f"gearbox {cfg.gearbox} is not released with engine {cfg.engine} "
            f"(compatible: {', '.join(gearbox['compatible_engines'])})",
        )]
    return []


@rule("market_homologation")
def check_market(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    market = catalog["markets"].get(cfg.market)
    engine = catalog["engines"].get(cfg.engine)
    if not market or not engine:
        return []
    findings = []
    if engine["fuel"] not in market["allowed_fuels"]:
        findings.append(_err(
            "market_homologation",
            f"{engine['fuel']} powertrain not allowed in market {cfg.market}",
        ))
    if not set(engine["emission_norms"]) & set(market["allowed_emission_norms"]):
        findings.append(_err(
            "market_homologation",
            f"engine {cfg.engine} emission norms {engine['emission_norms']} "
            f"not accepted in {cfg.market}",
        ))
    for opt in market.get("mandatory_options", []):
        if opt not in cfg.options:
            findings.append(_err(
                "market_homologation", f"option '{opt}' is mandatory in market {cfg.market}",
            ))
    return findings


@rule("option_dependencies")
def check_options(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    findings = []
    selected = set(cfg.options)
    fuel = catalog["engines"].get(cfg.engine, {}).get("fuel")
    reported_conflicts: set[frozenset] = set()

    for opt in sorted(selected):
        spec = catalog["options"].get(opt)
        if spec is None:
            continue
        for req in spec.get("requires", []):
            if req not in selected:
                findings.append(_err("option_dependencies", f"option '{opt}' requires '{req}'"))
        for other in spec.get("conflicts", []):
            pair = frozenset((opt, other))
            if other in selected and pair not in reported_conflicts:
                reported_conflicts.add(pair)
                findings.append(_err(
                    "option_dependencies", f"options '{opt}' and '{other}' cannot be combined",
                ))
        if fuel and fuel in spec.get("not_for_fuels", []):
            findings.append(_err(
                "option_dependencies", f"option '{opt}' is not available for {fuel} vehicles",
            ))
        only = spec.get("only_for_fuels")
        if fuel and only and fuel not in only:
            findings.append(_err(
                "option_dependencies",
                f"option '{opt}' is only available for {', '.join(only)} vehicles",
            ))
    return findings


@rule("ecu_software")
def check_ecu_versions(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    findings = []
    minimums = catalog.get("ecu_min_versions", {})

    for ecu, version in cfg.ecus.items():
        try:
            actual = parse_version(version)
        except ValueError:
            findings.append(_err("ecu_software", f"{ecu}: malformed software version '{version}'"))
            continue

        per_engine = minimums.get(ecu)
        if per_engine is None:
            findings.append(_warn("ecu_software", f"{ecu}: no reference version in catalog"))
            continue
        required = per_engine.get(cfg.engine, per_engine.get("*"))
        if required is None:
            findings.append(_warn(
                "ecu_software", f"{ecu}: not expected on engine {cfg.engine}",
            ))
            continue
        if actual < parse_version(required):
            findings.append(_err(
                "ecu_software", f"{ecu}: version {version} is below minimum {required}",
            ))

    # ECUs that must be present for this engine
    for ecu, per_engine in minimums.items():
        if cfg.engine in per_engine and ecu not in cfg.ecus:
            findings.append(_err(
                "ecu_software", f"{ecu} missing: required for engine {cfg.engine}",
            ))
    return findings


def compute_mass(cfg: PrototypeConfig, catalog: dict) -> float | None:
    engine = catalog["engines"].get(cfg.engine)
    gearbox = catalog["gearboxes"].get(cfg.gearbox)
    if not engine or not gearbox:
        return None
    options_mass = sum(
        catalog["options"][o]["mass_kg"] for o in set(cfg.options) if o in catalog["options"]
    )
    return round(
        catalog["vehicle"]["base_mass_kg"] + engine["mass_kg"] + gearbox["mass_kg"]
        + options_mass + cfg.test_payload_kg,
        1,
    )


@rule("mass_budget")
def check_mass(cfg: PrototypeConfig, catalog: dict) -> list[Finding]:
    mass = compute_mass(cfg, catalog)
    if mass is None:
        return []
    limit = catalog["vehicle"]["max_gross_mass_kg"]
    if mass > limit:
        return [_err("mass_budget", f"gross mass {mass} kg exceeds limit {limit} kg")]
    if mass > 0.97 * limit:
        return [_warn(
            "mass_budget", f"gross mass {mass} kg is within 3% of limit {limit} kg",
        )]
    return []
