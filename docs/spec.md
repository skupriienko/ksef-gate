# ksef-gate Specification

## 1. Scope & Guarantees

`ksef-gate` is a zero-dependency Python (`>=3.11`) pre-flight validation gate for Poland's **KSeF 2.0 `FA(3)`** statutory e-invoice XML schema (`http://crd.gov.pl/wzor/2025/06/25/13775/`).

It provides deterministic, exact-`Decimal` validation without network calls or third-party XML libraries:
1. **XXE & Size Guard**: Rejects `<!DOCTYPE` / `<!ENTITY` declarations and payloads exceeding `16 MiB`.
2. **FA(3) Structure**: Verifies root `<Faktura>` namespace, `<Naglowek>` (`KodFormularza` = `FA (3)`, `WariantFormularza` = `3`), `<Podmiot1>` (Seller), `<Podmiot2>` (Buyer), and `<Fa>`.
3. **Polish NIP Mod-11 Checksum**: Normalizes `PL` prefix/hyphens and checks 10-digit NIPs using weights `(6, 5, 7, 2, 3, 4, 5, 6, 7)` mod 11 (rejecting remainder `10` and all-zero NIPs).
4. **VAT & `P_13..P_15` Arithmetic**: Audits `P_13_1..P_13_11` net buckets and `P_14_1..P_14_5` VAT buckets against statutory Polish rates (`23%`/`22%`, `8%`/`7%`, `5%`, `4%`/`3%`, `0%`, `zw`, `oo`, `np`), reconciles `<FaWiersz>` line items (`P_8B * P_9A = P_11` and `P_12` bucket sums), checks `P_15` gross total, and flags `P_18A` split-payment (MPP) when gross `>= 15,000.00 PLN`.
5. **Offline24 KOD I QR**: Builds and verifies `https://{host}/invoice/{NIP}/{DD-MM-YYYY}/{Base64URL_SHA256}` URLs for `prod` (`qr.ksef.mf.gov.pl`), `test` (`qr-test.ksef.mf.gov.pl`), and `demo` (`qr-demo.ksef.mf.gov.pl`).

## 2. Public Interfaces

- **Python API** (`ksef_gate`):
  - `validate_fa3_xml(xml_bytes_or_str, *, strict=False, offline24_qr_url=None, env=KsefEnvironment.PROD) -> ValidationReport`
  - `validate_nip(nip) -> NipCheckResult`
  - `check_vat_arithmetic(summary_fields, lines=None) -> tuple[list[ValidationFinding], VatSummarySnapshot]`
  - `build_offline24_qr(xml_bytes_or_str, *, env=KsefEnvironment.PROD) -> Offline24QrPayload`
  - `verify_offline24_qr(qr_url, xml_bytes_or_str) -> Offline24QrVerifyResult`
- **CLI** (`ksef-gate`): `validate`, `nip`, `qr-build`, `qr-verify`, `healthcheck` (all support `--json`).
- **MCP Server** (`ksef-gate-mcp`): JSON-RPC 2.0 over stdio (`PROTOCOL_VERSION = "2026-07-28"`, `4 MiB` frame guard) exposing `ksef_validate_fa3_xml`, `ksef_validate_nip`, `ksef_build_offline24_qr`, `ksef_verify_offline24_qr`, and `ksef_check_vat_arithmetic`.
