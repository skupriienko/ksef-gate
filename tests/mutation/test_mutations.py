"""Mutation tests verifying single-character/single-cent tampering is caught."""

from __future__ import annotations

from ksef_fa3_xml_gate.engine import (
    build_offline24_qr,
    validate_fa3_xml,
    validate_nip,
    verify_offline24_qr,
)


def test_mutation_single_digit_nip_flip_detected() -> None:
    valid_nip = "5260250995"
    assert validate_nip(valid_nip).valid is True
    for idx in range(len(valid_nip)):
        orig_digit = int(valid_nip[idx])
        mutated_digit = (orig_digit + 1) % 10
        mutated = valid_nip[:idx] + str(mutated_digit) + valid_nip[idx + 1 :]
        assert validate_nip(mutated).valid is False


def test_mutation_p15_drift_detected(sample_fa3_xml: str) -> None:
    mutated = sample_fa3_xml.replace("<P_15>1230.00</P_15>", "<P_15>1230.05</P_15>")
    report = validate_fa3_xml(mutated)
    assert report.valid is False
    assert any(f.code == "KSEF_P15_ARITHMETIC_MISMATCH" for f in report.findings)


def test_mutation_xml_byte_change_breaks_offline24_qr(sample_fa3_xml: str) -> None:
    qr = build_offline24_qr(sample_fa3_xml)
    mutated_xml = sample_fa3_xml.replace("FV/2026/04/001", "FV/2026/04/002")
    res = verify_offline24_qr(qr.url, mutated_xml)
    assert res.valid is False
    assert any(f.code == "KSEF_QR_HASH_MISMATCH" for f in res.findings)


def test_mutation_wariant_formularza_detected(sample_fa3_xml: str) -> None:
    mutated = sample_fa3_xml.replace(
        "<WariantFormularza>3</WariantFormularza>",
        "<WariantFormularza>2</WariantFormularza>",
    )
    report = validate_fa3_xml(mutated)
    assert report.valid is False
    assert any(f.code == "KSEF_INVALID_WARIANT" for f in report.findings)
