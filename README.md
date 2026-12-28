# ksef-gate

![Version](https://img.shields.io/badge/version-1.0.1-blue)

**Stop Polish KSeF 2.0 `FA(3)` e-invoice rejections before they hit the Ministry of Finance API.**

## The Problem
A single bad NIP checksum, a 1-grosz `P_13..P_15` rounding drift, or a malformed Offline24 QR hash gets your invoice rejected at the KSeF gate — stalling payments and breaking ERP close cycles. `ksef-gate` catches every schema, XXE, NIP mod-11, exact-`Decimal` VAT, and Offline24 KOD I QR error locally in milliseconds with **zero third-party runtime dependencies**.

```text
  FA(3) XML Invoice
        |
        +--> ksef-gate (XXE + 16 MiB guard -> NIP mod-11 -> Decimal VAT -> Offline24 QR)
        |
        +--> PASS (pre-flight clean) | FAIL (exact schema/arithmetic finding)
```

## Quickstart

```bash
pip install ksef-gate

# Validate an FA(3) XML invoice (strict mode + JSON)
ksef-gate validate invoice.xml --strict --json

# Check a Polish 10-digit NIP mod-11 checksum
ksef-gate nip 5260250995 --json

# Build and verify an Offline24 KOD I QR URL
ksef-gate qr-build invoice.xml --env prod --json
ksef-gate qr-verify invoice.xml --qr "https://qr.ksef.mf.gov.pl/invoice/..." --json

# Run the MCP stdio JSON-RPC 2.0 server
ksef-gate-mcp
```

Python API (see [examples/validate_invoice.py](examples/validate_invoice.py)):

```python
from ksef_gate import KsefEnvironment, build_offline24_qr, validate_fa3_xml, validate_nip

assert validate_nip("5260250995").valid
qr = build_offline24_qr(xml_bytes, env=KsefEnvironment.PROD)
report = validate_fa3_xml(xml_bytes, strict=True, offline24_qr_url=qr.url)
assert report.valid
```

## Technical Architecture & Specialist Reference

- **XXE & Size Guard**: Rejects `<!DOCTYPE` / `<!ENTITY` declarations and payloads over `16 MiB` before `ElementTree` parsing.
- **FA(3) Schema Gate**: Verifies `http://crd.gov.pl/wzor/2025/06/25/13775/` namespace, `KodFormularza` (`FA (3)`), `WariantFormularza=3`, `Naglowek`, `Podmiot1`, `Podmiot2`, and `Fa` elements.
- **Polish NIP Mod-11**: Validates 10-digit NIPs against statutory weights `(6, 5, 7, 2, 3, 4, 5, 6, 7)` mod 11, rejecting remainder `10` and all-zero NIPs.
- **Exact `Decimal` VAT & `P_13..P_15` Engine**: Reconciles `P_13_1..P_13_11` net buckets, `P_14_1..P_14_5` VAT amounts, `FaWiersz` line items (`P_8B * P_9A = P_11`), `P_15` gross total, and `P_18A` split-payment (MPP) threshold (`>= 15,000.00 PLN`).
- **Offline24 KOD I QR**: Computes and verifies `Base64URL(SHA-256(xml_bytes))` against `qr.ksef.mf.gov.pl`, `qr-test.ksef.mf.gov.pl`, and `qr-demo.ksef.mf.gov.pl`.
- **MCP 2026-07-28 Stdio Server**: Exposes 5 tools (`ksef_validate_fa3_xml`, `ksef_validate_nip`, `ksef_build_offline24_qr`, `ksef_verify_offline24_qr`, `ksef_check_vat_arithmetic`) with a `4 MiB` frame guard. See [docs/spec.md](docs/spec.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md).

## Competitive Comparison Matrix

| Capability | `ksef-gate` | Official Ministry XSD | Full KSeF SaaS Gateway |
| :--- | :---: | :---: | :---: |
| Offline `FA(3)` pre-flight + NIP mod-11 | Yes | Partial | Yes |
| Exact `Decimal` `P_13..P_15` & MPP check | Yes | No | Partial |
| Offline24 KOD I QR builder/verifier | Yes | No | Yes |
| Zero-dep local CLI + MCP stdio | Yes | No | No |

## When NOT to Use

- **Not a KSeF API transport client**: `ksef-gate` does not sign XML with XAdES/qualified certificates or submit invoices to KSeF HTTP endpoints.
- **Not a substitute for XSD or tax advice**: A passing pre-flight check does not replace official Ministry of Finance XSD validation or Polish tax/legal counsel.
- **FA(2) legacy invoices**: Targets `FA(3)`; older `FA(2)` namespaces are flagged as unsupported.

## Licensing

- **Core**: Apache License, Version 2.0 ([LICENSE](LICENSE)).
- **Enterprise / Commercial**: Common Paper SLA v1.0 ([LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)).

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
