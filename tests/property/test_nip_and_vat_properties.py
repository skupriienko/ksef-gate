"""Property-based tests for Polish NIP mod-11, VAT arithmetic scaling, and QR roundtrips."""

from __future__ import annotations

from decimal import Decimal

from ksef_fa3_xml_gate.engine import (
    NIP_WEIGHTS,
    build_offline24_qr,
    check_vat_arithmetic,
    validate_nip,
    verify_offline24_qr,
)
from ksef_fa3_xml_gate.models import KsefEnvironment, Severity


def _make_valid_nip(prefix9: str) -> str | None:
    checksum = sum(int(prefix9[i]) * NIP_WEIGHTS[i] for i in range(9)) % 11
    if checksum == 10:
        return None
    return f"{prefix9}{checksum}"


def test_property_generated_nips_always_pass_mod11() -> None:
    tested = 0
    for seed in range(100000000, 100000250):
        candidate = _make_valid_nip(f"{seed:09d}")
        if candidate is None:
            continue
        res = validate_nip(candidate)
        assert res.valid is True
        assert res.normalized_nip == candidate
        tested += 1
    assert tested >= 150


def test_property_vat_23_8_5_buckets_exact_decimal_invariants() -> None:
    for net_cents in (100, 12345, 99999, 500000):
        net = (Decimal(net_cents) / Decimal("100")).quantize(Decimal("0.01"))
        vat23 = (net * Decimal("0.23")).quantize(Decimal("0.01"))
        vat8 = (net * Decimal("0.08")).quantize(Decimal("0.01"))
        p15 = net + net + vat23 + vat8
        findings = check_vat_arithmetic(
            {
                "P_13_1": f"{net:.2f}",
                "P_14_1": f"{vat23:.2f}",
                "P_13_2": f"{net:.2f}",
                "P_14_2": f"{vat8:.2f}",
                "P_15": f"{p15:.2f}",
            },
            currency="EUR",
        )
        assert not any(f.severity == Severity.ERROR for f in findings)


def test_property_offline24_qr_roundtrip_all_envs(sample_fa3_xml: str) -> None:
    for env in (KsefEnvironment.PROD, KsefEnvironment.TEST, KsefEnvironment.DEMO):
        qr = build_offline24_qr(sample_fa3_xml, env=env)
        verified = verify_offline24_qr(qr.url, sample_fa3_xml)
        assert verified.valid is True
        assert verified.expected_url == qr.url
