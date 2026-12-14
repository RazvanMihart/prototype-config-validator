import pytest

from validator.engine import validate
from validator.models import Severity
from validator.rules import compute_mass, parse_version


def rules_hit(result, severity=None):
    return {f.rule for f in result.findings if severity is None or f.severity is severity}


def test_baseline_config_is_valid(make_config, catalog):
    result = validate(make_config(), catalog)
    assert result.is_valid
    assert result.findings == []


@pytest.mark.parametrize("field", ["proto_id", "project", "market", "engine", "gearbox"])
def test_missing_required_field(make_config, catalog, field):
    result = validate(make_config(**{field: ""}), catalog)
    assert any(f.rule == "required_fields" and field in f.message for f in result.errors)


def test_unknown_codes_are_errors(make_config, catalog):
    result = validate(make_config(engine="X99", options=["ECALL", "ISA", "FCAM", "LASER"]), catalog)
    messages = [f.message for f in result.errors if f.rule == "known_codes"]
    assert "unknown engine 'X99'" in messages
    assert "unknown option code 'LASER'" in messages


def test_incompatible_gearbox(make_config, catalog):
    result = validate(make_config(engine="D15", gearbox="DCT7", ecus={"ECM": "3.8.4", "BCM": "7.1.0"}), catalog)
    assert "powertrain_compatibility" in rules_hit(result, Severity.ERROR)


def test_diesel_rejected_in_electric_only_market(make_config, catalog):
    result = validate(
        make_config(engine="D15", gearbox="MT6", market="NO",
                    ecus={"ECM": "3.8.4", "BCM": "7.1.0"},
                    options=["ECALL", "ISA", "FCAM"]),
        catalog,
    )
    msgs = " ".join(f.message for f in result.errors)
    assert "diesel powertrain not allowed in market NO" in msgs
    assert "HEATPUMP" in msgs  # mandatory in NO


def test_missing_mandatory_market_option(make_config, catalog):
    result = validate(make_config(options=["ISA", "FCAM"]), catalog)
    assert any("ECALL" in f.message for f in result.errors)


def test_option_requires_dependency(make_config, catalog):
    result = validate(make_config(options=["ECALL", "ISA", "FCAM", "ACC"]), catalog)
    assert any(f.message == "option 'ACC' requires 'RADAR'" for f in result.errors)


def test_conflicting_options_reported_once(make_config, catalog):
    result = validate(make_config(options=["ECALL", "ISA", "FCAM", "PANOROOF", "ROOFRAILS_HD"]), catalog)
    conflicts = [f for f in result.errors if "cannot be combined" in f.message]
    assert len(conflicts) == 1


def test_fuel_restricted_options(make_config, catalog):
    result = validate(make_config(options=["ECALL", "ISA", "FCAM", "HEATPUMP"]), catalog)
    assert any("only available for" in f.message for f in result.errors)


def test_duplicate_option_is_warning(make_config, catalog):
    result = validate(make_config(options=["ECALL", "ISA", "FCAM", "FCAM"]), catalog)
    assert result.is_valid
    assert "duplicate_options" in rules_hit(result, Severity.WARNING)


@pytest.mark.parametrize(
    "version,expected",
    [("4.2.0", (4, 2, 0)), ("v5.0.1", (5, 0, 1)), ("7.1", (7, 1, 0)), ("10", (10, 0, 0))],
)
def test_parse_version(version, expected):
    assert parse_version(version) == expected


@pytest.mark.parametrize("bad", ["", "4.x.1", "1.2.3.4", "abc"])
def test_parse_version_rejects_malformed(bad):
    with pytest.raises(ValueError):
        parse_version(bad)


def test_version_comparison_is_numeric_not_text(make_config, catalog):
    # "4.10.0" > "4.2.0" numerically, but "4.10.0" < "4.2.0" as text
    result = validate(make_config(ecus={"ECM": "4.10.0", "BCM": "7.1.0"}), catalog)
    assert result.is_valid


def test_ecu_below_minimum(make_config, catalog):
    result = validate(make_config(ecus={"ECM": "4.1.9", "BCM": "7.1.0"}), catalog)
    assert any("below minimum 4.2.0" in f.message for f in result.errors)


def test_required_ecu_missing(make_config, catalog):
    result = validate(make_config(ecus={"BCM": "7.1.0"}), catalog)
    assert any(f.message.startswith("ECM missing") for f in result.errors)


def test_malformed_ecu_version(make_config, catalog):
    result = validate(make_config(ecus={"ECM": "four", "BCM": "7.1.0"}), catalog)
    assert any("malformed" in f.message for f in result.errors)


def test_mass_computation(make_config, catalog):
    cfg = make_config(test_payload_kg=100)
    # base 1080 + E15T 118 + DCT7 71 + ECALL 0.4 + ISA 0 + FCAM 0.6 + payload 100
    assert compute_mass(cfg, catalog) == 1370.0


def test_mass_over_limit_is_error(make_config, catalog):
    result = validate(make_config(test_payload_kg=400), catalog)
    assert "mass_budget" in rules_hit(result, Severity.ERROR)


def test_mass_near_limit_is_warning(make_config, catalog):
    result = validate(make_config(test_payload_kg=340), catalog)  # 1610 kg, limit 1650
    assert result.is_valid
    assert "mass_budget" in rules_hit(result, Severity.WARNING)
