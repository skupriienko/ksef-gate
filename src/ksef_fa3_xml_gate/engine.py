"""Core KSeF 2.0 FA(3) XML validation, NIP mod-11, VAT arithmetic, and Offline24 QR engine."""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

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

FA3_NAMESPACE = "http://crd.gov.pl/wzor/2025/06/25/13775/"
FA2_NAMESPACE = "http://crd.gov.pl/wzor/2023/06/29/12648/"
MAX_XML_BYTES = 16 * 1024 * 1024  # 16 MiB
NIP_WEIGHTS: tuple[int, ...] = (6, 5, 7, 2, 3, 4, 5, 6, 7)

ENV_HOSTS: dict[KsefEnvironment, str] = {
    KsefEnvironment.PROD: "qr.ksef.mf.gov.pl",
    KsefEnvironment.TEST: "qr-test.ksef.mf.gov.pl",
    KsefEnvironment.DEMO: "qr-demo.ksef.mf.gov.pl",
}
HOST_TO_ENV: dict[str, KsefEnvironment] = {host: env for env, host in ENV_HOSTS.items()}

VALID_INVOICE_TYPES = frozenset({"VAT", "KOR", "ZAL", "ROZ", "UPR", "KOR_ZAL", "KOR_ROZ"})

# Map (P_13_field, P_14_field) -> allowed statutory VAT rates
RATE_BUCKETS: tuple[tuple[str, str | None, tuple[Decimal, ...]], ...] = (
    ("P_13_1", "P_14_1", (Decimal("0.23"), Decimal("0.22"))),
    ("P_13_2", "P_14_2", (Decimal("0.08"), Decimal("0.07"))),
    ("P_13_3", "P_14_3", (Decimal("0.05"),)),
    ("P_13_4", "P_14_4", (Decimal("0.04"), Decimal("0.03"))),
    ("P_13_5", "P_14_5", (Decimal("0.00"),)),
    ("P_13_6_1", None, (Decimal("0.00"),)),
    ("P_13_6_2", None, (Decimal("0.00"),)),
    ("P_13_6_3", None, (Decimal("0.00"),)),
    ("P_13_7", None, (Decimal("0.00"),)),
    ("P_13_8", None, (Decimal("0.00"),)),
    ("P_13_9", None, (Decimal("0.00"),)),
    ("P_13_10", None, (Decimal("0.00"),)),
    ("P_13_11", None, (Decimal("0.00"),)),
)

# Map FaWiersz P_12 rate codes to P_13 bucket name
P12_TO_P13_BUCKET: dict[str, str] = {
    "23": "P_13_1",
    "22": "P_13_1",
    "8": "P_13_2",
    "7": "P_13_2",
    "5": "P_13_3",
    "4": "P_13_4",
    "3": "P_13_4",
    "0 KR": "P_13_6_1",
    "0 WDT": "P_13_6_2",
    "0 EX": "P_13_6_3",
    "zw": "P_13_7",
    "np I": "P_13_8",
    "np II": "P_13_9",
    "oo": "P_13_10",
}

_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_XXE_RE = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)
_ISO_DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _namespace(tag: str) -> str | None:
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return None


def _find_child(parent: ET.Element, name: str) -> ET.Element | None:
    for child in parent:
        if _local_name(child.tag) == name:
            return child
    return None


def _find_children(parent: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in parent if _local_name(child.tag) == name]


def _child_text(parent: ET.Element, name: str) -> str | None:
    child = _find_child(parent, name)
    if child is None or child.text is None:
        return None
    text = child.text.strip()
    return text if text else None


def _parse_decimal(raw: str) -> Decimal | None:
    try:
        val = Decimal(raw.strip())
    except (InvalidOperation, ValueError):
        return None
    if not val.is_finite():
        return None
    return val


def validate_nip(nip: str) -> NipCheckResult:
    """Validate a Polish 10-digit NIP using the statutory mod-11 checksum."""
    cleaned = re.sub(r"[\s-]+", "", nip.strip().upper())
    if cleaned.startswith("PL"):
        cleaned = cleaned[2:]

    if len(cleaned) != 10 or not cleaned.isascii() or not cleaned.isdigit():
        return NipCheckResult(
            raw_input=nip,
            normalized_nip=None,
            valid=False,
            reason="NIP must contain exactly 10 ASCII digits (after optional 'PL' prefix).",
        )

    if cleaned == "0000000000":
        return NipCheckResult(
            raw_input=nip,
            normalized_nip=cleaned,
            valid=False,
            reason="All-zero NIP is invalid.",
        )

    weighted_sum = sum(int(cleaned[i]) * NIP_WEIGHTS[i] for i in range(9))
    checksum = weighted_sum % 11
    check_digit = int(cleaned[9])

    if checksum == 10 or checksum != check_digit:
        return NipCheckResult(
            raw_input=nip,
            normalized_nip=cleaned,
            valid=False,
            reason=f"Mod-11 checksum mismatch (computed={checksum}, expected_digit={check_digit}).",
        )

    return NipCheckResult(
        raw_input=nip,
        normalized_nip=cleaned,
        valid=True,
        reason="Valid Polish NIP (mod-11 checksum passed).",
    )


def check_vat_arithmetic(
    summary_fields: dict[str, str],
    lines: list[dict[str, str]] | None = None,
    currency: str = "PLN",
    mpp_flag: str | None = None,
) -> list[ValidationFinding]:
    """Verify KSeF FA(3) P_13..P_15 VAT arithmetic and optional FaWiersz line totals."""
    findings: list[ValidationFinding] = []
    parsed_summary: dict[str, Decimal] = {}

    for key, raw_val in summary_fields.items():
        dec = _parse_decimal(raw_val)
        if dec is None:
            findings.append(
                ValidationFinding(
                    code="KSEF_DECIMAL_INVALID",
                    severity=Severity.ERROR,
                    message=f"Field {key} contains non-finite or invalid decimal '{raw_val}'.",
                    xpath=f"/Faktura/Fa/{key}",
                )
            )
        else:
            parsed_summary[key] = dec

    net_total = Decimal("0.00")
    vat_total = Decimal("0.00")

    for net_key, vat_key, allowed_rates in RATE_BUCKETS:
        net_val = parsed_summary.get(net_key, Decimal("0.00"))
        net_total += net_val
        if vat_key is None:
            continue

        vat_val = parsed_summary.get(vat_key, Decimal("0.00"))
        vat_total += vat_val

        if net_val != Decimal("0.00") or vat_val != Decimal("0.00"):
            # Check if vat_val is within 0.05 tolerance of net_val * rate for any allowed rate
            # (allows for per-line rounding differences across large invoices)
            tolerance = Decimal("0.05")
            matched = any(abs((net_val * rate) - vat_val) <= tolerance for rate in allowed_rates)
            if not matched:
                rates_str = "/".join(f"{(r * 100):.0f}%" for r in allowed_rates)
                findings.append(
                    ValidationFinding(
                        code="KSEF_VAT_RATE_MISMATCH",
                        severity=Severity.ERROR,
                        message=(
                            f"{vat_key}={vat_val} does not match {net_key}={net_val} "
                            f"at statutory rate(s) {rates_str}."
                        ),
                        xpath=f"/Faktura/Fa/{vat_key}",
                    )
                )

    p15_val = parsed_summary.get("P_15")
    if p15_val is None:
        findings.append(
            ValidationFinding(
                code="KSEF_MISSING_P15",
                severity=Severity.ERROR,
                message="Mandatory gross total field P_15 is missing.",
                xpath="/Faktura/Fa/P_15",
            )
        )
    else:
        expected_p15 = net_total + vat_total
        if abs(p15_val - expected_p15) > Decimal("0.02"):
            findings.append(
                ValidationFinding(
                    code="KSEF_P15_ARITHMETIC_MISMATCH",
                    severity=Severity.ERROR,
                    message=f"P_15={p15_val} differs from sum(P_13)+sum(P_14)={expected_p15}.",
                    xpath="/Faktura/Fa/P_15",
                )
            )
        if currency == "PLN" and p15_val >= Decimal("15000.00") and mpp_flag != "1":
            findings.append(
                ValidationFinding(
                    code="KSEF_MPP_ADVISORY",
                    severity=Severity.WARNING,
                    message=(
                        f"P_15={p15_val} PLN >= 15000.00 PLN without Adnotacje/P_18A=1 "
                        "(mandatory Split Payment if Annex 15 goods/services apply)."
                    ),
                    xpath="/Faktura/Fa/Adnotacje/P_18A",
                )
            )

    if lines:
        bucket_line_sums: dict[str, Decimal] = {}
        for idx, line in enumerate(lines, start=1):
            p12 = line.get("P_12", "").strip()
            p11_raw = line.get("P_11")
            if p11_raw is None:
                continue
            p11 = _parse_decimal(p11_raw)
            if p11 is None:
                findings.append(
                    ValidationFinding(
                        code="KSEF_LINE_DECIMAL_INVALID",
                        severity=Severity.ERROR,
                        message=f"FaWiersz[{idx}] P_11='{p11_raw}' is not a valid decimal.",
                        xpath=f"/Faktura/Fa/FaWiersz[{idx}]/P_11",
                    )
                )
                continue

            qty_raw = line.get("P_8B")
            unit_price_raw = line.get("P_9A")
            if qty_raw is not None and unit_price_raw is not None:
                qty = _parse_decimal(qty_raw)
                unit_price = _parse_decimal(unit_price_raw)
                if qty is not None and unit_price is not None and abs((qty * unit_price) - p11) > Decimal("0.02"):
                    findings.append(
                        ValidationFinding(
                            code="KSEF_LINE_NET_MISMATCH",
                            severity=Severity.ERROR,
                            message=(
                                f"FaWiersz[{idx}] P_11={p11} != P_8B*P_9A ({qty}*{unit_price}={qty * unit_price})."
                            ),
                            xpath=f"/Faktura/Fa/FaWiersz[{idx}]/P_11",
                        )
                    )

            bucket = P12_TO_P13_BUCKET.get(p12)
            if bucket is None:
                findings.append(
                    ValidationFinding(
                        code="KSEF_UNKNOWN_VAT_RATE",
                        severity=Severity.ERROR,
                        message=f"FaWiersz[{idx}] has unrecognized FA(3) P_12 VAT rate '{p12}'.",
                        xpath=f"/Faktura/Fa/FaWiersz[{idx}]/P_12",
                    )
                )
            else:
                bucket_line_sums[bucket] = bucket_line_sums.get(bucket, Decimal("0.00")) + p11

        for bucket, line_sum in bucket_line_sums.items():
            summary_bucket_val = parsed_summary.get(bucket, Decimal("0.00"))
            if abs(line_sum - summary_bucket_val) > Decimal("0.02"):
                findings.append(
                    ValidationFinding(
                        code="KSEF_BUCKET_LINE_SUM_MISMATCH",
                        severity=Severity.ERROR,
                        message=f"Sum of FaWiersz P_11 for {bucket} ({line_sum}) != {bucket} ({summary_bucket_val}).",
                        xpath=f"/Faktura/Fa/{bucket}",
                    )
                )

    return findings


def _to_xml_bytes(xml_data: str | bytes) -> bytes:
    if isinstance(xml_data, bytes):
        return xml_data
    return xml_data.encode("utf-8")


def _parse_xml_safe(xml_bytes: bytes) -> tuple[ET.Element | None, list[ValidationFinding]]:
    findings: list[ValidationFinding] = []
    if len(xml_bytes) > MAX_XML_BYTES:
        findings.append(
            ValidationFinding(
                code="KSEF_XML_TOO_LARGE",
                severity=Severity.ERROR,
                message=f"XML payload exceeds {MAX_XML_BYTES} bytes limit.",
            )
        )
        return None, findings

    head_text = xml_bytes[:4096].decode("utf-8", errors="replace")
    if _XXE_RE.search(head_text) or _XXE_RE.search(xml_bytes.decode("utf-8", errors="replace")):
        findings.append(
            ValidationFinding(
                code="KSEF_XXE_FORBIDDEN",
                severity=Severity.ERROR,
                message="XML DOCTYPE/ENTITY declarations are forbidden (XXE protection).",
            )
        )
        return None, findings

    try:
        root = ET.fromstring(xml_bytes)  # noqa: S314
    except ET.ParseError as exc:
        findings.append(
            ValidationFinding(
                code="KSEF_XML_MALFORMED",
                severity=Severity.ERROR,
                message=f"Malformed XML: {exc}",
            )
        )
        return None, findings

    return root, findings


def _build_qr_from_parts(
    xml_bytes: bytes,
    seller_nip: str,
    p1_iso_date: str,
    env: KsefEnvironment,
) -> Offline24QrPayload:
    parsed_date = dt.date.fromisoformat(p1_iso_date)
    dd_mm_yyyy = parsed_date.strftime("%d-%m-%Y")
    digest = hashlib.sha256(xml_bytes).digest()
    b64url = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    host = ENV_HOSTS[env]
    url = f"https://{host}/invoice/{seller_nip}/{dd_mm_yyyy}/{b64url}"
    return Offline24QrPayload(
        environment=env,
        host=host,
        seller_nip=seller_nip,
        issue_date_dd_mm_yyyy=dd_mm_yyyy,
        xml_sha256_b64url=b64url,
        url=url,
    )


def build_offline24_qr(xml_data: str | bytes, env: KsefEnvironment = KsefEnvironment.PROD) -> Offline24QrPayload:
    """Build a KSeF 2.0 Offline24 KOD I QR verification URL from FA(3) XML."""
    xml_bytes = _to_xml_bytes(xml_data)
    root, findings = _parse_xml_safe(xml_bytes)
    if root is None:
        raise ValueError(findings[0].message if findings else "Failed to parse XML.")

    if _local_name(root.tag) != "Faktura":
        raise ValueError("Root element must be Faktura.")

    podmiot1 = _find_child(root, "Podmiot1")
    dane1 = _find_child(podmiot1, "DaneIdentyfikacyjne") if podmiot1 is not None else None
    raw_nip = _child_text(dane1, "NIP") if dane1 is not None else None
    if not raw_nip:
        raise ValueError("Missing Podmiot1/DaneIdentyfikacyjne/NIP.")

    nip_res = validate_nip(raw_nip)
    if not nip_res.valid or nip_res.normalized_nip is None:
        raise ValueError(f"Invalid seller NIP: {nip_res.reason}")

    fa = _find_child(root, "Fa")
    p1 = _child_text(fa, "P_1") if fa is not None else None
    if not p1:
        raise ValueError("Missing Fa/P_1 issue date.")

    return _build_qr_from_parts(xml_bytes, nip_res.normalized_nip, p1, env)


def verify_offline24_qr(qr_url: str, xml_data: str | bytes) -> Offline24QrVerifyResult:
    """Verify an Offline24 KOD I QR URL against FA(3) XML bytes, seller NIP, and P_1."""
    findings: list[ValidationFinding] = []
    parsed = urlparse(qr_url.strip())

    if parsed.scheme != "https" or parsed.netloc not in HOST_TO_ENV:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_INVALID_HOST",
                severity=Severity.ERROR,
                message=f"Unsupported KSeF QR scheme/host: {parsed.scheme}://{parsed.netloc}",
            )
        )
        return Offline24QrVerifyResult(valid=False, url=qr_url, expected_url=None, findings=findings)

    env = HOST_TO_ENV[parsed.netloc]
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) != 4 or parts[0] != "invoice":
        findings.append(
            ValidationFinding(
                code="KSEF_QR_INVALID_PATH",
                severity=Severity.ERROR,
                message="Expected QR path /invoice/{NIP}/{DD-MM-YYYY}/{Base64URL_SHA256}.",
            )
        )
        return Offline24QrVerifyResult(valid=False, url=qr_url, expected_url=None, findings=findings)

    _, qr_nip, qr_date, qr_hash = parts
    nip_res = validate_nip(qr_nip)
    if not nip_res.valid:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_INVALID_NIP",
                severity=Severity.ERROR,
                message=f"QR NIP invalid: {nip_res.reason}",
            )
        )

    try:
        expected_payload = build_offline24_qr(xml_data, env=env)
    except ValueError as exc:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_XML_ERROR",
                severity=Severity.ERROR,
                message=str(exc),
            )
        )
        return Offline24QrVerifyResult(valid=False, url=qr_url, expected_url=None, findings=findings)

    if qr_nip != expected_payload.seller_nip:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_NIP_MISMATCH",
                severity=Severity.ERROR,
                message=f"QR NIP {qr_nip} != XML seller NIP {expected_payload.seller_nip}.",
            )
        )
    if qr_date != expected_payload.issue_date_dd_mm_yyyy:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_DATE_MISMATCH",
                severity=Severity.ERROR,
                message=f"QR date {qr_date} != XML P_1 {expected_payload.issue_date_dd_mm_yyyy}.",
            )
        )
    if qr_hash != expected_payload.xml_sha256_b64url:
        findings.append(
            ValidationFinding(
                code="KSEF_QR_HASH_MISMATCH",
                severity=Severity.ERROR,
                message="QR SHA-256 Base64URL digest does not match XML bytes.",
            )
        )

    return Offline24QrVerifyResult(
        valid=len(findings) == 0,
        url=qr_url,
        expected_url=expected_payload.url,
        findings=findings,
    )


def validate_fa3_xml(
    xml_data: str | bytes,
    *,
    strict: bool = False,
    offline24_qr_url: str | None = None,
    env: KsefEnvironment = KsefEnvironment.PROD,
) -> ValidationReport:
    """Validate a Poland KSeF 2.0 FA(3) statutory e-Invoice XML document."""
    xml_bytes = _to_xml_bytes(xml_data)
    root, findings = _parse_xml_safe(xml_bytes)
    if root is None:
        return ValidationReport(valid=False, schema_variant=None, summary=None, findings=findings)

    if _local_name(root.tag) != "Faktura":
        findings.append(
            ValidationFinding(
                code="KSEF_INVALID_ROOT",
                severity=Severity.ERROR,
                message=f"Root element must be 'Faktura', got '{_local_name(root.tag)}'.",
                xpath="/",
            )
        )
        return ValidationReport(valid=False, schema_variant=None, summary=None, findings=findings)

    ns = _namespace(root.tag)
    if ns == FA2_NAMESPACE:
        findings.append(
            ValidationFinding(
                code="KSEF_LEGACY_FA2_NAMESPACE",
                severity=Severity.ERROR,
                message="Legacy FA(2) namespace detected; KSeF 2.0 requires FA(3) namespace.",
                xpath="/Faktura",
            )
        )
    elif ns is not None and ns != FA3_NAMESPACE:
        findings.append(
            ValidationFinding(
                code="KSEF_UNEXPECTED_NAMESPACE",
                severity=Severity.WARNING if not strict else Severity.ERROR,
                message=f"Unexpected XML namespace '{ns}'; expected '{FA3_NAMESPACE}'.",
                xpath="/Faktura",
            )
        )

    # 1. Naglowek
    schema_variant: str | None = None
    naglowek = _find_child(root, "Naglowek")
    if naglowek is None:
        findings.append(
            ValidationFinding(
                code="KSEF_MISSING_NAGLOWEK",
                severity=Severity.ERROR,
                message="Missing mandatory section Naglowek.",
                xpath="/Faktura/Naglowek",
            )
        )
    else:
        kod_form = _find_child(naglowek, "KodFormularza")
        if kod_form is None:
            findings.append(
                ValidationFinding(
                    code="KSEF_MISSING_KOD_FORMULARZA",
                    severity=Severity.ERROR,
                    message="Missing Naglowek/KodFormularza.",
                    xpath="/Faktura/Naglowek/KodFormularza",
                )
            )
        else:
            kod_sys = kod_form.attrib.get("kodSystemowy", "")
            if kod_sys != "FA (3)":
                findings.append(
                    ValidationFinding(
                        code="KSEF_INVALID_KOD_SYSTEMOWY",
                        severity=Severity.ERROR,
                        message=f"KodFormularza/@kodSystemowy must be 'FA (3)', got '{kod_sys}'.",
                        xpath="/Faktura/Naglowek/KodFormularza/@kodSystemowy",
                    )
                )

        schema_variant = _child_text(naglowek, "WariantFormularza")
        if schema_variant != "3":
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_WARIANT",
                    severity=Severity.ERROR,
                    message=f"WariantFormularza must be '3' for FA(3), got '{schema_variant}'.",
                    xpath="/Faktura/Naglowek/WariantFormularza",
                )
            )

        data_wytw = _child_text(naglowek, "DataWytworzeniaFa")
        if not data_wytw or not _ISO_DT_RE.match(data_wytw):
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_DATA_WYTWORZENIA",
                    severity=Severity.ERROR,
                    message="Naglowek/DataWytworzeniaFa must be an ISO-8601 timestamp.",
                    xpath="/Faktura/Naglowek/DataWytworzeniaFa",
                )
            )

    # 2. Podmiot1 (Seller)
    seller_nip_norm: str | None = None
    podmiot1 = _find_child(root, "Podmiot1")
    if podmiot1 is None:
        findings.append(
            ValidationFinding(
                code="KSEF_MISSING_PODMIOT1",
                severity=Severity.ERROR,
                message="Missing mandatory Seller section Podmiot1.",
                xpath="/Faktura/Podmiot1",
            )
        )
    else:
        dane1 = _find_child(podmiot1, "DaneIdentyfikacyjne")
        raw_seller_nip = _child_text(dane1, "NIP") if dane1 is not None else None
        if not raw_seller_nip:
            findings.append(
                ValidationFinding(
                    code="KSEF_MISSING_SELLER_NIP",
                    severity=Severity.ERROR,
                    message="Missing Podmiot1/DaneIdentyfikacyjne/NIP.",
                    xpath="/Faktura/Podmiot1/DaneIdentyfikacyjne/NIP",
                )
            )
        else:
            nip_res = validate_nip(raw_seller_nip)
            if not nip_res.valid:
                findings.append(
                    ValidationFinding(
                        code="KSEF_INVALID_SELLER_NIP",
                        severity=Severity.ERROR,
                        message=f"Seller NIP '{raw_seller_nip}' failed mod-11 check: {nip_res.reason}",
                        xpath="/Faktura/Podmiot1/DaneIdentyfikacyjne/NIP",
                    )
                )
            else:
                seller_nip_norm = nip_res.normalized_nip

        if dane1 is None or not _child_text(dane1, "Nazwa"):
            findings.append(
                ValidationFinding(
                    code="KSEF_MISSING_SELLER_NAME",
                    severity=Severity.ERROR,
                    message="Missing Podmiot1/DaneIdentyfikacyjne/Nazwa.",
                    xpath="/Faktura/Podmiot1/DaneIdentyfikacyjne/Nazwa",
                )
            )

        adres1 = _find_child(podmiot1, "Adres")
        if adres1 is None or not _child_text(adres1, "KodKraju") or not _child_text(adres1, "AdresL1"):
            findings.append(
                ValidationFinding(
                    code="KSEF_MISSING_SELLER_ADDRESS",
                    severity=Severity.ERROR,
                    message="Missing Podmiot1/Adres (KodKraju and AdresL1 required).",
                    xpath="/Faktura/Podmiot1/Adres",
                )
            )

    # 3. Podmiot2 (Buyer)
    buyer_nip_norm: str | None = None
    podmiot2 = _find_child(root, "Podmiot2")
    if podmiot2 is None:
        findings.append(
            ValidationFinding(
                code="KSEF_MISSING_PODMIOT2",
                severity=Severity.ERROR,
                message="Missing mandatory Buyer section Podmiot2.",
                xpath="/Faktura/Podmiot2",
            )
        )
    else:
        dane2 = _find_child(podmiot2, "DaneIdentyfikacyjne")
        if dane2 is None:
            findings.append(
                ValidationFinding(
                    code="KSEF_MISSING_BUYER_ID",
                    severity=Severity.ERROR,
                    message="Missing Podmiot2/DaneIdentyfikacyjne.",
                    xpath="/Faktura/Podmiot2/DaneIdentyfikacyjne",
                )
            )
        else:
            raw_buyer_nip = _child_text(dane2, "NIP")
            if raw_buyer_nip is not None:
                b_nip_res = validate_nip(raw_buyer_nip)
                if not b_nip_res.valid:
                    findings.append(
                        ValidationFinding(
                            code="KSEF_INVALID_BUYER_NIP",
                            severity=Severity.ERROR,
                            message=f"Buyer NIP '{raw_buyer_nip}' failed mod-11 check: {b_nip_res.reason}",
                            xpath="/Faktura/Podmiot2/DaneIdentyfikacyjne/NIP",
                        )
                    )
                else:
                    buyer_nip_norm = b_nip_res.normalized_nip
            else:
                has_alt_id = any(
                    _child_text(dane2, tag) is not None for tag in ("NrVatUE", "NrID", "BrakID")
                )
                if not has_alt_id:
                    findings.append(
                        ValidationFinding(
                            code="KSEF_MISSING_BUYER_IDENTIFIER",
                            severity=Severity.ERROR,
                            message="Podmiot2/DaneIdentyfikacyjne requires NIP, NrVatUE, NrID, or BrakID.",
                            xpath="/Faktura/Podmiot2/DaneIdentyfikacyjne",
                        )
                    )

        if strict and (_child_text(podmiot2, "JST") is None or _child_text(podmiot2, "GV") is None):
            findings.append(
                ValidationFinding(
                    code="KSEF_FA3_MISSING_JST_GV",
                    severity=Severity.WARNING,
                    message="FA(3) recommends Podmiot2/JST and Podmiot2/GV indicators (1 or 2).",
                    xpath="/Faktura/Podmiot2",
                )
            )

    # 4. Fa (Invoice Body)
    fa = _find_child(root, "Fa")
    summary: VatSummarySnapshot | None = None
    offline_qr: Offline24QrPayload | None = None

    if fa is None:
        findings.append(
            ValidationFinding(
                code="KSEF_MISSING_FA",
                severity=Severity.ERROR,
                message="Missing mandatory invoice body section Fa.",
                xpath="/Faktura/Fa",
            )
        )
    else:
        currency = _child_text(fa, "KodWaluty") or ""
        if not _CURRENCY_RE.match(currency):
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_CURRENCY",
                    severity=Severity.ERROR,
                    message=f"KodWaluty must be a 3-letter ISO 4217 code, got '{currency}'.",
                    xpath="/Faktura/Fa/KodWaluty",
                )
            )

        p1 = _child_text(fa, "P_1") or ""
        p1_valid = False
        try:
            dt.date.fromisoformat(p1)
            p1_valid = True
        except ValueError:
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_P1_DATE",
                    severity=Severity.ERROR,
                    message=f"Fa/P_1 must be a valid YYYY-MM-DD date, got '{p1}'.",
                    xpath="/Faktura/Fa/P_1",
                )
            )

        p2 = _child_text(fa, "P_2") or ""
        if not p2 or len(p2) > 256:
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_P2_NUMBER",
                    severity=Severity.ERROR,
                    message="Fa/P_2 invoice number must be 1..256 characters.",
                    xpath="/Faktura/Fa/P_2",
                )
            )

        inv_type = _child_text(fa, "RodzajFaktury") or ""
        if inv_type not in VALID_INVOICE_TYPES:
            findings.append(
                ValidationFinding(
                    code="KSEF_INVALID_RODZAJ_FAKTURY",
                    severity=Severity.ERROR,
                    message=f"RodzajFaktury '{inv_type}' not in {sorted(VALID_INVOICE_TYPES)}.",
                    xpath="/Faktura/Fa/RodzajFaktury",
                )
            )

        summary_fields: dict[str, str] = {}
        for net_key, vat_key, _ in RATE_BUCKETS:
            val = _child_text(fa, net_key)
            if val is not None:
                summary_fields[net_key] = val
            if vat_key is not None:
                v_val = _child_text(fa, vat_key)
                if v_val is not None:
                    summary_fields[vat_key] = v_val
        p15_text = _child_text(fa, "P_15")
        if p15_text is not None:
            summary_fields["P_15"] = p15_text

        adnotacje = _find_child(fa, "Adnotacje")
        mpp_flag = _child_text(adnotacje, "P_18A") if adnotacje is not None else None

        line_els = _find_children(fa, "FaWiersz")
        lines: list[dict[str, str]] = []
        for l_el in line_els:
            line_dict: dict[str, str] = {}
            for field_name in ("P_8B", "P_9A", "P_11", "P_12"):
                txt = _child_text(l_el, field_name)
                if txt is not None:
                    line_dict[field_name] = txt
            lines.append(line_dict)

        findings.extend(check_vat_arithmetic(summary_fields, lines=lines, currency=currency, mpp_flag=mpp_flag))

        net_acc = sum(
            (_parse_decimal(summary_fields[k]) or Decimal("0.00"))
            for k, _, _ in RATE_BUCKETS
            if k in summary_fields
        )
        vat_acc = sum(
            (_parse_decimal(summary_fields[vk]) or Decimal("0.00"))
            for _, vk, _ in RATE_BUCKETS
            if vk is not None and vk in summary_fields
        )
        summary = VatSummarySnapshot(
            currency=currency,
            invoice_number=p2,
            issue_date=p1,
            invoice_type=inv_type,
            seller_nip=seller_nip_norm,
            buyer_nip=buyer_nip_norm,
            net_total=f"{net_acc:.2f}",
            vat_total=f"{vat_acc:.2f}",
            gross_p15=summary_fields.get("P_15", "0.00"),
            line_count=len(line_els),
        )

        if seller_nip_norm is not None and p1_valid:
            offline_qr = _build_qr_from_parts(xml_bytes, seller_nip_norm, p1, env)

    if offline24_qr_url is not None:
        qr_res = verify_offline24_qr(offline24_qr_url, xml_bytes)
        findings.extend(qr_res.findings)

    has_errors = any(f.severity == Severity.ERROR for f in findings)
    return ValidationReport(
        valid=not has_errors,
        schema_variant=schema_variant,
        summary=summary,
        findings=findings,
        offline24_qr=offline_qr,
    )
