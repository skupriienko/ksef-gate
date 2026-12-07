"""Command-line interface for ksef-fa3-xml-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ksef_fa3_xml_gate import __version__
from ksef_fa3_xml_gate.engine import (
    build_offline24_qr,
    validate_fa3_xml,
    validate_nip,
    verify_offline24_qr,
)
from ksef_fa3_xml_gate.models import KsefEnvironment


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ksef-fa3-xml-gate",
        description="Poland KSeF 2.0 FA(3) XML, NIP mod-11, VAT P_13..P_15, and Offline24 QR Gate",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a KSeF 2.0 FA(3) XML file")
    p_val.add_argument("xml_path", type=Path, help="Path to FA(3) XML file")
    p_val.add_argument("--strict", action="store_true", help="Enable strict FA(3) checks")
    p_val.add_argument("--env", choices=["prod", "test", "demo"], default="prod", help="KSeF environment")
    p_val.add_argument("--offline24-qr", default=None, help="Optional Offline24 KOD I QR URL to verify")
    p_val.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_nip = sub.add_parser("nip", help="Validate a Polish 10-digit NIP mod-11 checksum")
    p_nip.add_argument("nip_value", help="Polish NIP (with or without PL prefix / hyphens)")
    p_nip.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_qrb = sub.add_parser("qr-build", help="Build Offline24 KOD I QR URL from FA(3) XML")
    p_qrb.add_argument("xml_path", type=Path, help="Path to FA(3) XML file")
    p_qrb.add_argument("--env", choices=["prod", "test", "demo"], default="prod", help="KSeF environment")
    p_qrb.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_qrv = sub.add_parser("qr-verify", help="Verify an Offline24 KOD I QR URL against FA(3) XML")
    p_qrv.add_argument("xml_path", type=Path, help="Path to FA(3) XML file")
    p_qrv.add_argument("--qr", required=True, help="Offline24 KOD I QR URL")
    p_qrv.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_hc = sub.add_parser("healthcheck", help="Check CLI readiness")
    p_hc.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for ksef-fa3-xml-gate CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "healthcheck":
        payload = {"status": "ok", "version": __version__, "schema": "FA(3)"}
        if args.as_json:
            print(json.dumps(payload))
        else:
            print(f"ksef-fa3-xml-gate {__version__} OK (FA(3))")
        return 0

    if args.command == "nip":
        res = validate_nip(args.nip_value)
        if args.as_json:
            print(json.dumps(res.to_dict()))
        else:
            state = "VALID" if res.valid else "INVALID"
            print(f"{state}: {res.reason}")
        return 0 if res.valid else 1

    xml_path: Path = args.xml_path
    if not xml_path.is_file():
        print(f"Error: file not found: {xml_path}", file=sys.stderr)
        return 2
    xml_bytes = xml_path.read_bytes()

    if args.command == "validate":
        report = validate_fa3_xml(
            xml_bytes,
            strict=args.strict,
            offline24_qr_url=args.offline24_qr,
            env=KsefEnvironment(args.env),
        )
        if args.as_json:
            print(json.dumps(report.to_dict()))
        else:
            state = "PASS" if report.valid else "FAIL"
            print(f"KSeF FA(3) Gate: {state} (errors={report.error_count}, warnings={report.warning_count})")
            for finding in report.findings:
                print(f"  [{finding.severity.value.upper()}] {finding.code}: {finding.message}")
        return 0 if report.valid else 1

    if args.command == "qr-build":
        try:
            qr = build_offline24_qr(xml_bytes, env=KsefEnvironment(args.env))
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(qr.to_dict()))
        else:
            print(qr.url)
        return 0

    if args.command == "qr-verify":
        qrv = verify_offline24_qr(args.qr, xml_bytes)
        if args.as_json:
            print(json.dumps(qrv.to_dict()))
        else:
            state = "VALID" if qrv.valid else "INVALID"
            print(f"Offline24 QR: {state}")
            for finding in qrv.findings:
                print(f"  [{finding.severity.value.upper()}] {finding.code}: {finding.message}")
        return 0 if qrv.valid else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
