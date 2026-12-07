"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for ksef-fa3-xml-gate."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from ksef_fa3_xml_gate import __version__
from ksef_fa3_xml_gate.engine import (
    build_offline24_qr,
    check_vat_arithmetic,
    validate_fa3_xml,
    validate_nip,
    verify_offline24_qr,
)
from ksef_fa3_xml_gate.license_guard import check_license
from ksef_fa3_xml_gate.models import KsefEnvironment, Severity

PROTOCOL_VERSION = "2026-07-28"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024  # 4 MiB guard

TOOLS: list[dict[str, Any]] = [
    {
        "name": "ksef_validate_fa3_xml",
        "description": (
            "Validate a Poland KSeF 2.0 FA(3) statutory e-Invoice XML document "
            "(XXE guard, schema, NIP mod-11, P_13..P_15 VAT arithmetic, and optional Offline24 QR)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "xml": {"type": "string", "description": "UTF-8 KSeF FA(3) XML content."},
                "strict": {"type": "boolean", "default": False},
                "env": {"type": "string", "enum": ["prod", "test", "demo"], "default": "prod"},
                "offline24_qr_url": {"type": "string", "description": "Optional Offline24 KOD I QR URL."},
            },
            "required": ["xml"],
        },
    },
    {
        "name": "ksef_validate_nip",
        "description": "Validate a Polish 10-digit NIP tax identifier using the statutory mod-11 checksum.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nip": {"type": "string", "description": "Polish NIP (e.g. '5260250995' or 'PL 526-025-09-95')."},
            },
            "required": ["nip"],
        },
    },
    {
        "name": "ksef_build_offline24_qr",
        "description": "Build a KSeF 2.0 Offline24 KOD I QR verification URL from FA(3) XML.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "xml": {"type": "string", "description": "UTF-8 KSeF FA(3) XML content."},
                "env": {"type": "string", "enum": ["prod", "test", "demo"], "default": "prod"},
            },
            "required": ["xml"],
        },
    },
    {
        "name": "ksef_verify_offline24_qr",
        "description": "Verify a KSeF 2.0 Offline24 KOD I QR URL against FA(3) XML bytes, seller NIP, and P_1 date.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "qr_url": {"type": "string", "description": "Offline24 KOD I QR URL."},
                "xml": {"type": "string", "description": "UTF-8 KSeF FA(3) XML content."},
            },
            "required": ["qr_url", "xml"],
        },
    },
    {
        "name": "ksef_check_vat_arithmetic",
        "description": "Audit KSeF FA(3) P_13..P_15 summary buckets and FaWiersz line items using exact Decimal math.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "summary_fields": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": "Mapping of P_13_*, P_14_*, and P_15 decimal strings.",
                },
                "lines": {
                    "type": "array",
                    "items": {"type": "object", "additionalProperties": {"type": "string"}},
                    "description": "Optional list of FaWiersz dicts (P_8B, P_9A, P_11, P_12).",
                },
                "currency": {"type": "string", "default": "PLN"},
                "mpp_flag": {"type": "string", "description": "Optional Adnotacje/P_18A flag ('1' or '2')."},
            },
            "required": ["summary_fields"],
        },
    },
]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text_result(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload)}],
        "isError": is_error,
    }


def _dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "ksef_validate_fa3_xml":
        xml_text = str(args.get("xml", ""))
        strict = bool(args.get("strict", False))
        env_raw = str(args.get("env", "prod"))
        qr_url = args.get("offline24_qr_url")
        report = validate_fa3_xml(
            xml_text,
            strict=strict,
            offline24_qr_url=str(qr_url) if qr_url is not None else None,
            env=KsefEnvironment(env_raw),
        )
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    if name == "ksef_validate_nip":
        nip_val = str(args.get("nip", ""))
        res = validate_nip(nip_val)
        return _tool_text_result(res.to_dict(), is_error=not res.valid)

    if name == "ksef_build_offline24_qr":
        xml_text = str(args.get("xml", ""))
        env_raw = str(args.get("env", "prod"))
        try:
            qr = build_offline24_qr(xml_text, env=KsefEnvironment(env_raw))
        except ValueError as exc:
            return _tool_text_result({"error": str(exc)}, is_error=True)
        return _tool_text_result(qr.to_dict(), is_error=False)

    if name == "ksef_verify_offline24_qr":
        qr_url = str(args.get("qr_url", ""))
        xml_text = str(args.get("xml", ""))
        res_qr = verify_offline24_qr(qr_url, xml_text)
        return _tool_text_result(res_qr.to_dict(), is_error=not res_qr.valid)

    if name == "ksef_check_vat_arithmetic":
        summary_fields = {str(k): str(v) for k, v in dict(args.get("summary_fields", {})).items()}
        raw_lines = args.get("lines")
        lines = (
            [{str(k): str(v) for k, v in dict(item).items()} for item in raw_lines]
            if isinstance(raw_lines, list)
            else None
        )
        currency = str(args.get("currency", "PLN"))
        mpp_flag = str(args["mpp_flag"]) if args.get("mpp_flag") is not None else None
        findings = check_vat_arithmetic(summary_fields, lines=lines, currency=currency, mpp_flag=mpp_flag)
        has_errors = any(f.severity == Severity.ERROR for f in findings)
        return _tool_text_result(
            {"valid": not has_errors, "findings": [f.to_dict() for f in findings]},
            is_error=has_errors,
        )

    raise KeyError(f"Unknown tool: {name}")


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 MCP request."""
    method = msg.get("method")
    req_id = msg.get("id")

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "ksef-fa3-xml-gate", "version": __version__},
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        lic = check_license()
        if not lic.authorized:
            return _jsonrpc_error(req_id, -32002, f"License required: {lic.reason}")

        params = msg.get("params")
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params: expected object.")
        tool_name = params.get("name")
        if not isinstance(tool_name, str):
            return _jsonrpc_error(req_id, -32602, "Invalid params: missing tool name.")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params: arguments must be an object.")
        try:
            result = _dispatch_tool(tool_name, arguments)
        except KeyError as exc:
            return _jsonrpc_error(req_id, -32601, str(exc))
        except (ValueError, TypeError) as exc:
            return _jsonrpc_error(req_id, -32602, str(exc))
        return _jsonrpc_result(req_id, result)

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve_stdio(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    """Run the MCP stdio JSON-RPC 2.0 loop with a 4 MiB line guard."""
    for raw_line in stdin:
        if len(raw_line.encode("utf-8", errors="replace")) > MAX_MESSAGE_BYTES:
            err = _jsonrpc_error(None, -32600, f"Message exceeds {MAX_MESSAGE_BYTES} bytes limit.")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        stripped = raw_line.strip()
        if not stripped:
            continue

        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            err = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        if not isinstance(payload, dict):
            err = _jsonrpc_error(None, -32600, "Invalid Request: expected JSON object.")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        response = handle_request(payload)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()

    return 0


def main() -> int:
    """Entry point for ksef-fa3-xml-gate-mcp."""
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
