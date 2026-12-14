from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    message: str

    def to_dict(self) -> dict:
        return {"rule": self.rule, "severity": self.severity.value, "message": self.message}


@dataclass
class PrototypeConfig:
    proto_id: str
    project: str
    market: str
    engine: str
    gearbox: str
    ecus: dict[str, str] = field(default_factory=dict)
    options: list[str] = field(default_factory=list)
    test_payload_kg: float = 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "PrototypeConfig":
        return cls(
            proto_id=str(data.get("proto_id", "")),
            project=str(data.get("project", "")),
            market=str(data.get("market", "")),
            engine=str(data.get("engine", "")),
            gearbox=str(data.get("gearbox", "")),
            ecus={str(k): str(v) for k, v in (data.get("ecus") or {}).items()},
            options=[str(o) for o in (data.get("options") or [])],
            test_payload_kg=float(data.get("test_payload_kg", 0) or 0),
        )


@dataclass
class ValidationResult:
    config: PrototypeConfig
    source: str
    findings: list[Finding] = field(default_factory=list)
    computed_mass_kg: float | None = None

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.WARNING]

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {
            "proto_id": self.config.proto_id,
            "source": self.source,
            "valid": self.is_valid,
            "computed_mass_kg": self.computed_mass_kg,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "findings": [f.to_dict() for f in self.findings],
        }
