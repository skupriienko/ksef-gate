"""Data models for KSeF 2.0 FA(3) XML validation, NIP checks, and Offline24 QR payloads."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    """Validation finding severity."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class KsefEnvironment(StrEnum):
    """KSeF 2.0 QR verification environments."""

    PROD = "prod"
    TEST = "test"
    DEMO = "demo"


@dataclass(frozen=True, slots=True)
class ValidationFinding:
    """Single deterministic validation finding."""

    code: str
    severity: Severity
    message: str
    xpath: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding to a JSON-compatible dictionary."""
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "xpath": self.xpath,
        }


@dataclass(frozen=True, slots=True)
class NipCheckResult:
    """Result of Polish 10-digit NIP mod-11 validation."""

    raw_input: str
    normalized_nip: str | None
    valid: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize NIP check result."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Offline24QrPayload:
    """KSeF 2.0 Offline24 KOD I QR payload."""

    environment: KsefEnvironment
    host: str
    seller_nip: str
    issue_date_dd_mm_yyyy: str
    xml_sha256_b64url: str
    url: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize Offline24 QR payload."""
        return {
            "environment": self.environment.value,
            "host": self.host,
            "seller_nip": self.seller_nip,
            "issue_date_dd_mm_yyyy": self.issue_date_dd_mm_yyyy,
            "xml_sha256_b64url": self.xml_sha256_b64url,
            "url": self.url,
        }


@dataclass(frozen=True, slots=True)
class Offline24QrVerifyResult:
    """Verification result for an Offline24 KOD I QR URL against FA(3) XML."""

    valid: bool
    url: str
    expected_url: str | None
    findings: list[ValidationFinding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize Offline24 QR verification result."""
        return {
            "valid": self.valid,
            "url": self.url,
            "expected_url": self.expected_url,
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass(frozen=True, slots=True)
class VatSummarySnapshot:
    """Extracted FA(3) VAT summary and gross total."""

    currency: str
    invoice_number: str
    issue_date: str
    invoice_type: str
    seller_nip: str | None
    buyer_nip: str | None
    net_total: str
    vat_total: str
    gross_p15: str
    line_count: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize VAT summary snapshot."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Complete KSeF 2.0 FA(3) Gate validation report."""

    valid: bool
    schema_variant: str | None
    summary: VatSummarySnapshot | None
    findings: list[ValidationFinding] = field(default_factory=list)
    offline24_qr: Offline24QrPayload | None = None

    @property
    def error_count(self) -> int:
        """Return count of error-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        """Return count of warning-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "valid": self.valid,
            "schema_variant": self.schema_variant,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "summary": self.summary.to_dict() if self.summary else None,
            "offline24_qr": self.offline24_qr.to_dict() if self.offline24_qr else None,
            "findings": [f.to_dict() for f in self.findings],
        }
