from __future__ import annotations

import json

from .models import ValidationResult


def to_text(results: list[ValidationResult]) -> str:
    lines = []
    for r in results:
        status = "PASS" if r.is_valid else "FAIL"
        mass = f"{r.computed_mass_kg} kg" if r.computed_mass_kg is not None else "n/a"
        lines.append(
            f"[{status}] {r.config.proto_id or '?'}  ({r.source})  "
            f"mass={mass}  errors={len(r.errors)}  warnings={len(r.warnings)}"
        )
        for f in r.findings:
            lines.append(f"    {f.severity.value:<7} {f.rule:<26} {f.message}")
    passed = sum(r.is_valid for r in results)
    lines.append("")
    lines.append(f"Summary: {passed}/{len(results)} configurations valid")
    return "\n".join(lines)


def to_json(results: list[ValidationResult]) -> str:
    return json.dumps(
        {
            "summary": {
                "total": len(results),
                "valid": sum(r.is_valid for r in results),
                "invalid": sum(not r.is_valid for r in results),
            },
            "results": [r.to_dict() for r in results],
        },
        indent=2,
    )


def to_markdown(results: list[ValidationResult]) -> str:
    out = [
        "# Prototype configuration report",
        "",
        "| Prototype | Status | Mass (kg) | Errors | Warnings |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        status = "PASS" if r.is_valid else "FAIL"
        out.append(
            f"| {r.config.proto_id} | {status} | {r.computed_mass_kg} | "
            f"{len(r.errors)} | {len(r.warnings)} |"
        )
    for r in results:
        if r.findings:
            out += ["", f"## {r.config.proto_id}", ""]
            out += [f"- **{f.severity.value}** `{f.rule}`: {f.message}" for f in r.findings]
    return "\n".join(out) + "\n"
