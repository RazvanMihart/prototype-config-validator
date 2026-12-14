# prototype-config-validator

![CI](https://github.com/RazvanMihart/prototype-config-validator/actions/workflows/ci.yml/badge.svg)

A command-line tool that checks prototype vehicle build configurations **before** they reach the workshop.

When prototype vehicles are configured for validation testing, a single wrong combination (a gearbox not released for that engine, an ECU flashed with outdated software, an option missing its prerequisite, a market-mandatory system left out) can cost days of rework or invalidate a test campaign. This tool encodes those checks as rules and runs them on every configuration file, locally or in CI.

> All part numbers, codes and limits in this repository are **fictional**. The project is a demonstration of the approach, not of any real vehicle program.

## What it checks

| Rule | Severity | Example |
|---|---|---|
| `required_fields` | error | `market` is empty |
| `known_codes` | error | engine `X99` not in the catalog |
| `powertrain_compatibility` | error | gearbox `DCT7` not released with engine `D15` |
| `market_homologation` | error | diesel not allowed in `NO`; `ECALL` mandatory in `FR` |
| `option_dependencies` | error | `ACC` requires `RADAR` and `FCAM`; `PANOROOF` conflicts with `ROOFRAILS_HD`; `HEATPUMP` only for EV/hybrid |
| `ecu_software` | error / warning | `ECM` at `3.7.9`, minimum for this engine is `3.8.4`; required ECU missing |
| `mass_budget` | error / warning | gross mass above the test-fleet limit, or within 3% of it |
| `duplicate_options` | warning | the same option code listed twice |

All reference data (engines, gearboxes, markets, minimum ECU software versions, options) lives in [`data/catalog.yaml`](data/catalog.yaml), so the rules can be updated without touching the code.

## Quick start

```bash
git clone https://github.com/RazvanMihart/prototype-config-validator.git
cd prototype-config-validator
pip install -r requirements.txt

python -m validator examples/configs
```

Example output for the intentionally broken configuration:

```
[FAIL] PX-003  (examples/configs/proto_003_invalid.yaml)  mass=1344.9 kg  errors=9  warnings=2
    WARNING duplicate_options          option 'WHEELS_19' listed 2 times
    ERROR   powertrain_compatibility   gearbox DCT7 is not released with engine D15 (compatible: E15T)
    ERROR   market_homologation        diesel powertrain not allowed in market NO
    ERROR   market_homologation        engine D15 emission norms ['EURO6E'] not accepted in NO
    ERROR   market_homologation        option 'HEATPUMP' is mandatory in market NO
    ERROR   option_dependencies        option 'ISA' requires 'FCAM'
    ERROR   option_dependencies        options 'PANOROOF' and 'ROOFRAILS_HD' cannot be combined
    ERROR   option_dependencies        option 'TOWBAR' requires 'COOLING_HD'
    ERROR   ecu_software               ECM: version 3.7.9 is below minimum 3.8.4
    ERROR   ecu_software               BCM: version 7.0.9 is below minimum 7.1.0
    WARNING ecu_software               TCU: no reference version in catalog
```

### Options

```
python -m validator PATH [PATH ...] [--catalog FILE] [--format text|json|markdown] [-o FILE] [--strict]
```

- `--format json` – machine-readable output for dashboards or other tools
- `--format markdown -o report.md` – a report to attach to a test request
- `--strict` – warnings also fail the run
- exit code `0` = all valid, `1` = at least one invalid configuration, `2` = no files found

## Configuration file format

```yaml
proto_id: PX-001
project: PX
market: FR
engine: E15T
gearbox: DCT7
ecus:
  ECM: "4.3.1"
  BCM: "7.2.0"
  ADAS: "3.1.0"
options: [ECALL, ISA, FCAM, RADAR, ACC, LKA, WHEELS_18]
test_payload_kg: 150
```

## Design notes

- **Rules are plain functions** registered with a decorator (`validator/rules.py`). Adding a check means writing one function; it runs automatically.
- **Data-driven catalog**: compatibility matrices and limits are YAML, not code.
- **Numeric version comparison**: `4.10.0` is correctly newer than `4.2.0` (a text comparison would say the opposite), and `7.1` is treated as `7.1.0`.
- **YAML "Norway problem" handled**: standard YAML 1.1 parsing turns `NO` into `False`. The loader only accepts `true`/`false` as booleans, so the market code survives. There is a test for it.
- **CI**: GitHub Actions runs the 35 unit tests on Python 3.10 and 3.12, validates the good example configurations and uploads a Markdown report as a build artifact.

## Project structure

```
validator/
  cli.py        command-line interface
  engine.py     loading YAML and running all rules
  rules.py      validation rules
  models.py     dataclasses for configs, findings and results
  report.py     text / JSON / Markdown reports
data/catalog.yaml
examples/configs/   3 valid and 1 intentionally invalid configuration
tests/              pytest suite
```

## Running the tests

```bash
pytest -v
```

## License

MIT
