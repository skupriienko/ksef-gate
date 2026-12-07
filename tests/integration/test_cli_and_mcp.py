"""Integration tests for CLI commands and MCP 2026-07-28 stdio JSON-RPC 2.0 server."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from ksef_fa3_xml_gate import cli
from ksef_fa3_xml_gate.mcp_server import PROTOCOL_VERSION, serve_stdio


def test_cli_validate_qr_build_verify_and_healthcheck(
    tmp_path: Path,
    sample_fa3_xml: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    xml_file = tmp_path / "invoice.xml"
    xml_file.write_text(sample_fa3_xml, encoding="utf-8")

    assert cli.main(["healthcheck", "--json"]) == 0
    hc_out = json.loads(capsys.readouterr().out)
    assert hc_out["status"] == "ok"

    assert cli.main(["nip", "5260250995", "--json"]) == 0
    nip_out = json.loads(capsys.readouterr().out)
    assert nip_out["valid"] is True

    assert cli.main(["qr-build", str(xml_file), "--env", "test", "--json"]) == 0
    qr_out = json.loads(capsys.readouterr().out)
    qr_url = qr_out["url"]
    assert qr_url.startswith("https://qr-test.ksef.mf.gov.pl/invoice/")

    assert cli.main(["qr-verify", str(xml_file), "--qr", qr_url, "--json"]) == 0
    qrv_out = json.loads(capsys.readouterr().out)
    assert qrv_out["valid"] is True

    assert cli.main(["validate", str(xml_file), "--offline24-qr", qr_url, "--json"]) == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["valid"] is True


def test_mcp_stdio_full_session(sample_fa3_xml: str) -> None:
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": PROTOCOL_VERSION}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "ksef_validate_fa3_xml", "arguments": {"xml": sample_fa3_xml}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "ksef_validate_nip", "arguments": {"nip": "5260250995"}},
        },
    ]
    stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout = io.StringIO()
    assert serve_stdio(stdin=stdin, stdout=stdout) == 0

    responses = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(responses) == 5
    assert responses[0]["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert responses[1]["result"] == {}
    assert len(responses[2]["result"]["tools"]) >= 4

    val_payload = json.loads(responses[3]["result"]["content"][0]["text"])
    assert val_payload["valid"] is True

    nip_payload = json.loads(responses[4]["result"]["content"][0]["text"])
    assert nip_payload["valid"] is True
