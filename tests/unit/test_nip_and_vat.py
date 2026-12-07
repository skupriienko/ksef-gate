"""Unit tests for NIP mod-11, FA(3) schema, VAT arithmetic, XXE guard, and license guard."""

from __future__ import annotations

import pytest

from ksef_fa3_xml_gate.engine import check_vat_arithmetic, validate_fa3_xml, validate_nip
from ksef_fa3_xml_gate.license_guard import check_license
from ksef_fa3_xml_gate.models import Severity


def test_validate_nip_valid_formats() -> None:
    assert validate_nip("5260250995").valid is True
    assert validate_nip("PL 526-025-09-95").valid is True
    assert validate_nip("7010001453").normalized_nip == "7010001453"


def test_validate_nip_rejects_invalid_and_zeros() -> None:
    assert validate_nip("0000000000").valid is False
    assert validate_nip("5260250994").valid is False
    assert validate_nip("12345").valid is False


def test_valid_fa3_xml_passes(sample_fa3_xml: str) -> None:
    report = validate_fa3_xml(sample_fa3_xml, strict=True)
    assert report.valid is True
    assert report.error_count == 0
    assert report.schema_variant == "3"
    assert report.summary is not None
    assert report.summary.gross_p15 == "1230.00"
    assert report.offline24_qr is not None
    assert report.offline24_qr.url.startswith("https://qr.ksef.mf.gov.pl/invoice/5260250995/15-04-2026/")


def test_xxe_doctype_is_blocked(sample_fa3_xml: str) -> None:
    xxe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>' + sample_fa3_xml[38:]
    report = validate_fa3_xml(xxe_xml)
    assert report.valid is False
    assert any(f.code == "KSEF_XXE_FORBIDDEN" for f in report.findings)


def test_legacy_fa2_namespace_rejected(sample_fa3_xml: str) -> None:
    fa2_xml = sample_fa3_xml.replace(
        "http://crd.gov.pl/wzor/2025/06/25/13775/",
        "http://crd.gov.pl/wzor/2023/06/29/12648/",
    )
    report = validate_fa3_xml(fa2_xml)
    assert report.valid is False
    assert any(f.code == "KSEF_LEGACY_FA2_NAMESPACE" for f in report.findings)


def test_mpp_advisory_above_15000_pln() -> None:
    findings = check_vat_arithmetic(
        {"P_13_1": "20000.00", "P_14_1": "4600.00", "P_15": "24600.00"},
        currency="PLN",
        mpp_flag="2",
    )
    assert any(f.code == "KSEF_MPP_ADVISORY" and f.severity == Severity.WARNING for f in findings)


def test_license_guard_enforcement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KSEF_GATE_ENFORCE_LICENSE", "0")
    assert check_license().authorized is True

    monkeypatch.setenv("KSEF_GATE_ENFORCE_LICENSE", "1")
    monkeypatch.delenv("KSEF_GATE_LICENSE_KEY", raising=False)
    assert check_license().authorized is False

    monkeypatch.setenv("KSEF_GATE_LICENSE_KEY", "ksef_gate_live_0123456789abcdef")
    assert check_license().authorized is True
