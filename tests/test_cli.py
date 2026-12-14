import json

from validator.cli import main
from validator.engine import load_yaml


def test_norway_market_code_is_not_parsed_as_boolean(tmp_path):
    # Classic YAML 1.1 pitfall: NO would become False with yaml.safe_load
    f = tmp_path / "c.yaml"
    f.write_text("market: NO\nflag: true\n")
    data = load_yaml(f)
    assert data["market"] == "NO"
    assert data["flag"] is True


def test_examples_exit_code_and_json(examples_dir, capsys):
    code = main([str(examples_dir), "--format", "json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1  # proto_003 is intentionally invalid
    assert out["summary"] == {"total": 4, "valid": 3, "invalid": 1}
    invalid = [r for r in out["results"] if not r["valid"]]
    assert invalid[0]["proto_id"] == "PX-003"


def test_single_valid_file_exits_zero(examples_dir, capsys):
    assert main([str(examples_dir / "proto_001_petrol_fr.yaml")]) == 0
    assert "[PASS] PX-001" in capsys.readouterr().out


def test_strict_mode_fails_on_warnings(examples_dir):
    # proto_002 has only a mass warning
    assert main([str(examples_dir / "proto_002_ev_no.yaml")]) == 0
    assert main([str(examples_dir / "proto_002_ev_no.yaml"), "--strict"]) == 1


def test_markdown_report_to_file(examples_dir, tmp_path):
    out = tmp_path / "report.md"
    main([str(examples_dir), "--format", "markdown", "-o", str(out)])
    text = out.read_text()
    assert text.startswith("# Prototype configuration report")
    assert "| PX-003 | FAIL |" in text


def test_empty_directory(tmp_path, capsys):
    assert main([str(tmp_path)]) == 2
