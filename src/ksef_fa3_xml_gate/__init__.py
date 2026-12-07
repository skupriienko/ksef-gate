"""Poland KSeF 2.0 FA(3) Statutory e-Invoice XML, NIP, VAT, and Offline24 QR Gate."""

from __future__ import annotations

from ksef_fa3_xml_gate.engine import (
    FA3_NAMESPACE,
    build_offline24_qr,
    check_vat_arithmetic,
    validate_fa3_xml,
    validate_nip,
    verify_offline24_qr,
)
from ksef_fa3_xml_gate.license_guard import LicenseStatus, check_license
from ksef_fa3_xml_gate.models import (
    KsefEnvironment,
    NipCheckResult,
    Offline24QrPayload,
    Offline24QrVerifyResult,
    Severity,
    ValidationFinding,
    ValidationReport,
    VatSummarySnapshot,
)

__version__ = "1.0.0"

__all__ = [
    "FA3_NAMESPACE",
    "KsefEnvironment",
    "LicenseStatus",
    "NipCheckResult",
    "Offline24QrPayload",
    "Offline24QrVerifyResult",
    "Severity",
    "ValidationFinding",
    "ValidationReport",
    "VatSummarySnapshot",
    "__version__",
    "build_offline24_qr",
    "check_license",
    "check_vat_arithmetic",
    "validate_fa3_xml",
    "validate_nip",
    "verify_offline24_qr",
]
