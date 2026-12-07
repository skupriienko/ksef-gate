"""Fuzz tests for malformed XML, non-finite decimals, garbage NIPs, and MCP 4 MiB frame guard."""

from __future__ import annotations

import io
import json

from ksef_fa3_xml_gate.engine import check_vat_arithmetic, validate_fa3_xml, validate_nip
from ksef_fa3_xml_gate.mcp_server import MAX_MESSAGE_BYTES, serve_stdio


def test_fuzz_malformed_xml_never_crashes() -> None:
    payloads = ["", "   ", "<Faktura>", "<Faktura><Fa></Faktura>", "\x00\xff\xfe", "<OtherRoot/>"]
    for payload in payloads:
        report = validate_fa3_xml(payload)
        assert report.valid is False
        assert report.error_count >= 1


def test_fuzz_non_finite_decimals_rejected() -> None:
    for bad_val in ("NaN", "Infinity", "-Infinity", "abc", "", "12.34.56"):
        findings = check_vat_arithmetic({"P_13_1": bad_val, "P_14_1": "0.00", "P_15": "0.00"})
        assert any(f.code == "KSEF_DECIMAL_INVALID" for f in findings)


def test_fuzz_garbage_nips_never_crash() -> None:
    for bad in ("", "PL", "PL-123", "ABCDEFGHIJ", "5260250995\n", "99999999999999"):
        res = validate_nip(bad)
        assert isinstance(res.valid, bool)


def test_fuzz_mcp_4mib_guard_and_bad_json() -> None:
    oversized = "x" * (MAX_MESSAGE_BYTES + 128)
    stdin = io.StringIO(oversized + "\n{not-json}\n[]\n")
    stdout = io.StringIO()
    rc = serve_stdio(stdin=stdin, stdout=stdout)
    assert rc == 0
    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(lines) == 3
    assert lines[0]["error"]["code"] == -32600
    assert lines[1]["error"]["code"] == -32700
    assert lines[2]["error"]["code"] == -32600
