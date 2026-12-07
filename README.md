# ksef-fa3-xml-gate

Zero-dependency Poland **KSeF 2.0 FA(3)** Statutory e-Invoice XML, Polish **NIP mod-11** checksum, **VAT rate / `P_13..P_15`** arithmetic, and **Offline24 QR** payload Gate.

## Features

- **FA(3) Schema & XXE Security Gate**: Rejects `<!DOCTYPE` / `<!ENTITY` XML External Entity payloads, verifies KSeF 2.0 `FA (3)` `KodFormularza` (`WariantFormularza=3`), `Naglowek`, `Podmiot1` (Seller), `Podmiot2` (Buyer), and `Fa` mandatory elements.
- **Polish NIP Mod-11 Checksum**: Exact `[6, 5, 7, 2, 3, 4, 5, 6, 7]` weighted mod-11 validation (rejecting remainder `10` and all-zero NIPs).
- **Exact `Decimal` VAT & `P_13..P_15` Arithmetic**: Verifies `P_13_1..P_13_11` net buckets, `P_14_1..P_14_5` VAT amounts against statutory Polish VAT rates (`23%`, `8%`, `5%`, `4%`, `0%`, `zw`, `oo`, `np`), `FaWiersz` line-item totals, `P_15` gross total, and `P_18A` split-payment (MPP) threshold (`>= 15,000.00 PLN`).
- **Offline24 KOD I QR Payload Gate**: Builds and verifies `https://qr.ksef.mf.gov.pl/invoice/{NIP}/{DD-MM-YYYY}/{Base64URL_SHA256}` URLs for KSeF 2.0 Offline24 mode.
- **MCP 2026-07-28 Stdio Server**: Exposes 5 deterministic JSON-RPC 2.0 tools over stdio with a 4 MiB frame guard.

## Installation & Usage

Requires Python `>= 3.11` with zero third-party runtime dependencies.

```bash
# Validate an FA(3) XML invoice
ksef-fa3-xml-gate validate invoice.xml --json

# Check a Polish NIP
ksef-fa3-xml-gate nip 5260250995 --json

# Build Offline24 QR URL
ksef-fa3-xml-gate qr-build invoice.xml --env prod --json

# Start MCP stdio server
ksef-fa3-xml-gate-mcp
```

## Licensing

- **Core**: Apache License, Version 2.0 ([LICENSE](LICENSE)).
- **Enterprise / Commercial**: Common Paper SLA v1.0 ([LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)).
