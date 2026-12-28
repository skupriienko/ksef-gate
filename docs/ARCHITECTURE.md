# `ksef-gate` Architecture (`v1.0.1`)

`ksef-gate` is a zero-dependency local pre-flight validator for Poland's **KSeF 2.0 `FA(3)`** structured XML e-invoicing standard. It blocks XXE/billion-laughs attacks, enforces the `16 MiB` payload ceiling, verifies the official `FA(3)` namespace and required sections, validates Polish 10-digit NIP mod-11 checksums, reconciles exact `Decimal` VAT arithmetic (`P_13..P_15` and `P_18A` split-payment threshold), and builds/verifies Offline24 KOD I QR URLs (`Base64URL(SHA-256(xml_bytes))`) before any invoice touches the Ministry of Finance API.

## 1. Local Pre-Flight Validation Pipeline

```text
  FA(3) XML Invoice Bytes (raw UTF-8, <= 16 MiB)
        |
        v  1. Security Gate (XXE & Size Guard)
  Reject <!DOCTYPE / <!ENTITY and payloads > 16 MiB before ElementTree parse
        |
        v  2. FA(3) Schema Gate
  Namespace http://crd.gov.pl/wzor/2025/06/25/13775/
  Verify KodFormularza (FA (3)), WariantFormularza=3, Naglowek, Podmiot1, Podmiot2, Fa
        |
        +--> 3a. Polish NIP Mod-11 Checksum
        |        Weights (6, 5, 7, 2, 3, 4, 5, 6, 7) mod 11; reject remainder 10 & all-zero
        |
        +--> 3b. Exact Decimal VAT & P_13..P_15 Reconciliation
        |        FaWiersz (P_8B * P_9A = P_11), P_13_1..P_13_11 net, P_14_1..P_14_5 VAT,
        |        P_15 gross total, P_18A MPP split-payment (>= 15,000.00 PLN)
        |
        +--> 3c. Offline24 KOD I QR (build_offline24_qr / verify)
                 Base64URL(SHA-256(xml_bytes)) -> qr.ksef.mf.gov.pl | qr-test | qr-demo
        |
        v  4. Structured Report (PASS | FAIL with exact findings)
  ksef-gate CLI (--strict --json)  |  Python API  |  ksef-gate-mcp (4 MiB frame guard)
```

## 2. Core Components & Real API Surface

| Surface | Symbol / Command | Purpose | Invariant |
| :--- | :--- | :--- | :--- |
| **XML Validator** | `ksef_gate.validate_fa3_xml(xml_bytes, strict, offline24_qr_url)` | Full XXE, schema, NIP, VAT, and QR validation | Zero network egress |
| **NIP Validator** | `ksef_gate.validate_nip(nip)` | 10-digit Polish NIP mod-11 check | Rejects remainder `10` & all-zero |
| **QR Builder** | `ksef_gate.build_offline24_qr(xml_bytes, env)` | Computes Offline24 KOD I QR URL | `KsefEnvironment.PROD/TEST/DEMO` |
| **Environment Enum** | `ksef_gate.KsefEnvironment` | Maps environment to official `qr*.ksef.mf.gov.pl` host | Exact official domains |
| **CLI Validate** | `ksef-gate validate invoice.xml --strict --json` | Pre-flight CI/CD gate | Non-zero exit on finding |
| **CLI NIP** | `ksef-gate nip 5260250995 --json` | Standalone NIP mod-11 check | Deterministic JSON output |
| **CLI QR** | `ksef-gate qr-build` / `ksef-gate qr-verify` | Generates & verifies Offline24 QR URLs | Exact `SHA-256` match |
| **MCP Server** | `ksef-gate-mcp` (`stdio` JSON-RPC 2.0) | 5 compliance tools (`4 MiB` frame guard) | `MCP 2026-07-28` compliant |

## 3. Exposed MCP Tools (`ksef-gate-mcp`)

1. `ksef_validate_fa3_xml` — Runs the complete XXE, `FA(3)` schema, NIP, `Decimal` VAT, and optional QR check.
2. `ksef_validate_nip` — Verifies a 10-digit Polish NIP against statutory mod-11 weights.
3. `ksef_build_offline24_qr` — Generates a deterministic Offline24 KOD I verification URL.
4. `ksef_verify_offline24_qr` — Compares a scanned/embedded QR URL against `Base64URL(SHA-256(xml_bytes))`.
5. `ksef_check_vat_arithmetic` — Reconciles `FaWiersz` line items against `P_13..P_15` summary totals and `P_18A`.

## 4. Why Exact `Decimal` Arithmetic Is Mandatory

Binary floating-point (`float`) silently introduces 1-grosz (`0.01 PLN`) rounding errors across multi-line invoices with mixed VAT rates (`23%`, `8%`, `5%`, `0%`, exempt). `ksef-gate` uses Python's standard-library `decimal.Decimal` exclusively so every `P_8B * P_9A = P_11` line total, `P_13_1..P_13_11` net bucket, `P_14_1..P_14_5` VAT sum, and `P_15` gross total reconciles exactly before Ministry of Finance submission.

## 5. AIAG-VDA FMEA Controls

| Failure Mode | Potential Effect | Severity | Detection / Control | Mitigation |
| :--- | :--- | :-: | :--- | :--- |
| XXE / entity-expansion XML attack | Arbitrary file read or DoS | Critical | Reject `<!DOCTYPE` / `<!ENTITY` pre-parse | Fail closed before `ElementTree` |
| Oversized XML payload (`> 16 MiB`) | Memory exhaustion | High | Hard `16 MiB` byte guard | Reject immediately |
| Invalid `FA(3)` namespace or version | Instant KSeF API rejection | High | Exact namespace `2025/06/25/13775/` check | Return structured schema finding |
| Bad Polish NIP checksum (mod-11) | Rejected `Podmiot1`/`Podmiot2` | High | Statutory weights `(6,5,7,2,3,4,5,6,7)` | Reject remainder `10` & all-zero |
| 1-grosz rounding drift (`P_13..P_15`) | Payment stall / ERP close error | High | Exact `Decimal` line-to-header reconciliation | Flag exact bucket/line mismatch |
| Missing `P_18A` MPP split-payment | Regulatory compliance violation | High | Threshold check `>= 15,000.00 PLN` | Emit explicit `P_18A` finding |
| Mismatched Offline24 KOD I QR hash | Buyer/KAS verification failure | High | `Base64URL(SHA-256(xml_bytes))` check | Block invalid QR URL |
| Oversized MCP JSON-RPC frame | Server hang / memory spike | Medium | Hard `4 MiB` MCP frame guard | Reject oversized frame cleanly |

## 6. Design Trade-Offs

- **Why pure Python stdlib instead of `lxml`/`libxml2`?** Zero C-extension build failures and zero third-party runtime dependencies make `ksef-gate` trivial to run inside air-gapped CI containers and agent harnesses.
- **Why local pre-flight instead of direct KSeF submission?** Invoice XML contains sensitive financial/taxpayer data; catching 99% of structural and arithmetic bugs locally prevents unnecessary API round-trips and premature failed submissions.
- **Why exact `Offline24` QR hashing?** Poland's KSeF 2.0 mandate explicitly requires QR verification links for offline-issued invoices uploaded by the next business day.

## 7. Packaging & Verification Layout

- `pyproject.toml`: Python `>= 3.11` package configuration and `ksef-gate` / `ksef-gate-mcp` entrypoints.
- `examples/validate_invoice.py`: Runnable end-to-end validation and QR verification example.
- `docs/spec.md`: Normative technical specification and exit codes.
- `tests/`: Unit, integration, and arithmetic edge-case suite.

## 8. Operational Checklist

- Run `ksef-gate validate invoice.xml --strict --json` before calling any live KSeF submission client (e.g., `go-ksef-client` or ERP connector).
- Always select the matching `KsefEnvironment` (`PROD`, `TEST`, or `DEMO`) when building Offline24 QR URLs.
- Keep `ksef-gate-mcp` behind local `stdio` transport; do not expose unauthenticated tax validation over public networks.
- Re-check Ministry of Finance `FA(3)` XSD updates whenever new schema variants are published.
- Never commit real taxpayer NIPs or production invoices into test fixtures.
- Preserve exact `Decimal` precision across all invoice total calculations.
- Verify `--strict` mode rejects missing optional-but-recommended fields in production release pipelines.
- Confirm exit code `0` for valid invoices and non-zero for any schema/NIP/VAT/QR finding.

## 9. Related Documentation

- [README.md](../README.md) — Quickstart, CLI, Python API, and license.
- [COMPETITIVE_RESEARCH.md](COMPETITIVE_RESEARCH.md) — Comparison vs `ksefuj` (`@ksefuj/validator`), `ksef-fa-java`, `go-ksef-client`/`go-ksef-cli`, and commercial KSeF gateways.

## 10. Extension Boundaries

- Do **not** embed XAdES signing certificates or live KSeF API tokens inside `ksef-gate`; pair it downstream with a dedicated submission client (`alapierre/go-ksef-client` or ERP connector).
- Do **not** add mandatory network calls (e.g., live NBP currency fetches) to the offline validation path.
- Keep all XML parsing strictly XXE-safe (`<!DOCTYPE` and `<!ENTITY` banned).
- Preserve deterministic JSON output schemas for automated ERP and CI/CD integration.
- Validate any future `FA(4)` schema revisions in parallel without breaking `FA(3)` backward compatibility.
- Maintain zero third-party runtime dependencies in `pyproject.toml`.
- Keep cold CLI startup fast for synchronous pre-submission hooks.
- Document every statutory threshold (`15,000.00 PLN` MPP, `16 MiB` XML guard, `4 MiB` MCP frame guard) explicitly in both code and docs.
- Verify all unit tests pass across supported Python versions before each release tag.
- Re-check `validate_fa3_xml()` findings against official Ministry of Finance sample XML fixtures after rule updates.

## Additional Compliance Notes

- Offline24 KOD I QR digests bind directly to raw `xml_bytes` (`Base64URL(SHA-256)`).
- Always re-verify `P_13..P_15` buckets after any line-item edit prior to submission.
- Zero external runtime dependencies ensure predictable behavior in air-gapped CI.
- `ksef-gate-mcp` enforces strict JSON-RPC 2.0 framing under the `4 MiB` guard.
