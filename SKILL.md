---
name: ksef-gate
description: Zero-dependency Poland KSeF 2.0 FA(3) Statutory e-Invoice XML, Polish NIP mod-11 checksum, VAT rate/P_13..P_15 arithmetic, & Offline24 QR payload Gate.
---

# Skill: Poland KSeF 2.0 FA(3) Statutory e-Invoice XML Gate

Use `ksef-gate` to validate Polish KSeF 2.0 `FA(3)` XML invoices, verify 10-digit NIP mod-11 checksums, audit `P_13..P_15` and `FaWiersz` VAT arithmetic with exact `Decimal` precision, and build or verify Offline24 KOD I QR verification URLs.

## CLI Commands

```bash
# 1. Validate a KSeF 2.0 FA(3) XML invoice
ksef-gate validate invoice.xml --json

# 2. Validate with strict mode and Offline24 QR verification
ksef-gate validate invoice.xml --strict --offline24-qr "https://qr.ksef.mf.gov.pl/invoice/..."

# 3. Validate a Polish NIP mod-11 checksum
ksef-gate nip 5260250995 --json

# 4. Build an Offline24 KOD I QR payload URL
ksef-gate qr-build invoice.xml --env prod --json

# 5. Verify an Offline24 KOD I QR URL against XML bytes
ksef-gate qr-verify invoice.xml --qr "https://qr.ksef.mf.gov.pl/invoice/..." --json

# 6. Run the MCP stdio JSON-RPC 2.0 server (2026-07-28)
ksef-gate-mcp
```
