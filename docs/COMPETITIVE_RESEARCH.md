# Competitive Research: `ksef-gate` vs Poland KSeF 2.0 `FA(3)` Validators (2025–2026)

## Executive Summary

`ksef-gate` (`v1.0.1`) is a zero-dependency, offline Python pre-flight validator and `stdio` MCP server for Poland's **KSeF 2.0 `FA(3)`** structured XML e-invoicing mandate. It enforces XXE/`16 MiB` guards, verifies the official `FA(3)` namespace (`http://crd.gov.pl/wzor/2025/06/25/13775/`), checks Polish 10-digit NIP mod-11 checksums, reconciles exact `Decimal` VAT buckets (`P_13..P_15` and `P_18A` split-payment `>= 15,000.00 PLN`), and builds/verifies Offline24 KOD I QR URLs (`Base64URL(SHA-256(xml_bytes))`).

Under Poland's phased KSeF 2.0 rollout (**February 1, 2026** for large enterprises `> PLN 200M` and universal receiving; **April 1, 2026** for all other VAT-registered businesses; **January 1, 2027** for micro-entrepreneurs `<= PLN 10,000/month`), every invoice failing schema or business-rule validation is rejected at the Ministry of Finance API gateway. Open-source alternatives exist in TypeScript/Wasm (**`ksefuj`**), Java (**`ksef-fa-java`**), and Go (**`go-ksef-client` / `go-ksef-cli`**)—none of which ship as a zero-dependency Python library with a native `stdio` MCP server.

## Key Research Findings (2025–2026)

1. **Phased KSeF 2.0 mandatory rollout creates hard compliance deadlines:** Mandatory issuance started **February 1, 2026** (turnover `> PLN 200M`) and expanded **April 1, 2026** to remaining VAT taxpayers, with micro-entrepreneurs (`<= PLN 10,000/month`) following **January 1, 2027**; receiving via KSeF became universal **February 1, 2026** — [RTC Suite KSeF 2.0](https://rtcsuite.com/), [Melasoft KSeF Timeline](https://melasoft.com/).
2. **`FA(3)` replaced `FA(2)` as the mandatory logical XML structure:** Official validation requires strict compliance with the Ministry of Finance `FA(3)` XSD plus business logic (VAT breakdowns, GTU codes, `Podmiot3`, `Adnotacje`) — [Invopop KSeF Guide](https://www.invopop.com/), [Marosavat](https://marosavat.com/).
3. **Offline24 mode makes local SHA-256 & QR verification critical:** During unexpected outages, invoices generated in **Offline24** mode must be uploaded by the next business day and carry a verifiable QR code linking back to the central KSeF repository — [KSeF Offline24](https://ksefgpt.pl/).
4. **`ksefuj` (`@ksefuj/validator`) pioneered client-side Wasm validation:** Runs official XSDs locally in the browser via `libxml2-wasm` so sensitive invoices never leave the user's machine, plus business-rule checks and PDF preview renderers — [ksefuj / GitHub](https://github.com/ksefuj/ksefuj), [ksefuj.to](https://ksefuj.to/).
5. **`alapierre/ksef-fa-java` anchors JVM ERP parsing:** Maps raw `FA(2)` and `FA(3)` XML structures into typed Java objects for enterprise JVM integrations — [ksef-fa-java](https://github.com/alapierre/ksef-fa-java).
6. **`alapierre/go-ksef-client` & `go-ksef-cli` lead Go submission workflows:** Handles XAdES authentication, cryptographic session management, batch ZIP uploads, and QR code generation against KSeF 2.0 API endpoints — [go-ksef-client](https://github.com/alapierre/go-ksef-client).

## Named Competitor Profiles

### `ksefuj` (`@ksefuj/validator`, `ksefuj.to`)
Open-source TypeScript/WebAssembly validator using `libxml2-wasm` for full client-side XSD validation, plus business rules (VAT breakdowns in PLN for FX invoices, IBAN format, UTF-8 checks), CLI (`ksef-validate`), and PDF QR previewing. Ideal for browser/Node.js workflows, whereas `ksef-gate` targets zero-dependency Python CI/CD and `stdio` MCP agents.

### `alapierre/ksef-fa-java`
Production-focused Java library mapping `FA(2)` and `FA(3)` XML invoices into native Java models. Best suited for enterprise JVM/Spring ERPs, but introduces a JVM runtime rather than a lightweight zero-dep Python package.

### `alapierre/go-ksef-client` & `go-ksef-cli`
High-performance Go client library and CLI handling live KSeF 2.0 authentication (certificates/tokens, XAdES), interactive submissions, and batch ZIP exports. Complements `ksef-gate`: validate locally with `ksef-gate`, then transmit via `go-ksef-cli`.

### Commercial KSeF SaaS Gateways (`Seeburger`, `Edicom`, `RTC Suite`)
Managed enterprise CTC platforms providing end-to-end ERP connectors, live Ministry of Finance submission, SLA-backed uptime, and archival storage. Appropriate for multinational corporations requiring managed clearance, but carry recurring licensing costs and external data-egress requirements.

### Official Ministry of Finance XSD Schemas
The canonical legal source of truth for structural XML validity. However, raw XSDs alone do not perform exact `Decimal` cross-line VAT arithmetic reconciliation (`P_8B * P_9A = P_11`), Offline24 KOD I QR hashing, or MCP JSON-RPC 2.0 tool serving.

## 10-Dimension Competitive Comparison Matrix

| Dimension | `ksef-gate` (`v1.0.1`) | `ksefuj` (`@ksefuj/validator`) | `ksef-fa-java` | `go-ksef-client` | Official XSD |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Runtime Stack** | **Python 3.11+ (0 deps)** | TS / WebAssembly | Java / JVM | Go binary | Schema files only |
| **2. Zero-Egress Offline Validation** | **Yes** (100% local) | **Yes** (Wasm) | **Yes** | Submission client | **Yes** |
| **3. `FA(3)` Schema Validation** | **Yes** (`2025/06/25/13775/`) | **Yes** (full `libxml2`) | **Yes** (FA2/FA3) | API-validated | **Canonical** |
| **4. XXE & Size Guards (`16 MiB`)** | **Yes** (pre-parse) | Wasm sandboxed | JVM parser config | Client-side | N/A |
| **5. Polish NIP Mod-11 Check** | **Yes** (weights `6..7`) | **Yes** | Model-level | Client-side | Regex only |
| **6. Exact `Decimal` `P_13..P_15`** | **Yes** (+ `P_18A` MPP) | **Yes** | Custom check | No | No |
| **7. Offline24 KOD I QR Hash/Verify** | **Yes** (`Base64URL SHA-256`) | **Yes** (+ PDF preview) | Partial | **Yes** | No |
| **8. Live KSeF 2.0 API Submission** | No (pre-flight only) | No | Via companion client | **Yes** (XAdES/TLS) | No |
| **9. Native `stdio` MCP Server** | **Yes** (5 tools, `4 MiB`) | No | No | No | No |
| **10. CI/CD Python Ergonomics** | **Native (`--strict --json`)** | Node/CLI | Maven/Gradle | Go CLI | External tool |

## When Competitors Are Strictly Superior

Choose an alternative tool instead of `ksef-gate` when your workflow matches its core focus:

- **Full `libxml2` XSD validation inside the browser or Node.js with PDF QR preview:** Choose **`ksefuj`** (`@ksefuj/validator`).
- **Live KSeF 2.0 authentication, XAdES signing, and batch ZIP submission:** Choose **`alapierre/go-ksef-client` / `go-ksef-cli`**.
- **Enterprise Java/Spring ERP XML object mapping (`FA(2)` & `FA(3)`):** Choose **`alapierre/ksef-fa-java`**.
- **Managed multi-country CTC clearance with SLAs and archival:** Choose a commercial gateway (**Seeburger**, **RTC Suite**, **Edicom**).

## Verified Primary Sources

1. `ksefuj` (`@ksefuj/validator`) — `https://github.com/ksefuj/ksefuj`, `https://ksefuj.to/`
2. `alapierre/ksef-fa-java` — `https://github.com/alapierre/ksef-fa-java`
3. `alapierre/go-ksef-client` — `https://github.com/alapierre/go-ksef-client`
4. RTC Suite KSeF 2.0 Timeline & Offline24 — `https://rtcsuite.com/`
5. Melasoft Poland KSeF Mandate Schedule — `https://melasoft.com/`
6. Invopop KSeF Overview — `https://www.invopop.com/`
7. KSeF Offline24 Technical Guide — `https://ksefgpt.pl/`

## Detailed Evaluation Rubric

| Axis | `ksef-gate` | `ksefuj` | `ksef-fa-java` | `go-ksef-client` |
| :--- | :--- | :--- | :--- | :--- |
| **Install Footprint** | **0 PyPI deps** | Node + Wasm | JVM + Maven | Single Go binary |
| **Agent / MCP Readiness** | **Native (`ksef-gate-mcp`)** | None | None | None |
| **Arithmetic Precision** | **Exact `Decimal`** | JS/Wasm checks | Java `BigDecimal` | API-side |
| **Security Posture** | **XXE + 16 MiB + 4 MiB** | Browser sandbox | JVM XML config | TLS/XAdES |
| **Live Submission** | Out of scope | Out of scope | Companion client | **Built-in** |
| **Auditability** | Pure Python stdlib | TypeScript/Wasm | Java | Go |

## Complementary Production Pipeline

1. **ERP Export:** Generate candidate `FA(3)` XML invoice locally.
2. **Pre-Flight Gate (`ksef-gate`):** Run `ksef-gate validate invoice.xml --strict --json` to catch XXE, namespace, NIP mod-11, `P_13..P_15` `Decimal` VAT, `P_18A` MPP, and Offline24 QR errors in milliseconds.
3. **Live Submission (`go-ksef-client` or ERP connector):** Transmit only verified invoices to the Ministry of Finance API.
4. **Offline24 Contingency:** Archive `ksef-gate qr-build` output alongside the XML for next-business-day upload verification.

## Risk & Limitation Summary

- **No live KSeF submission:** `ksef-gate` intentionally omits certificate management, XAdES signing, and HTTP API transport.
- **No full `libxml2` XSD engine:** Structural checks cover the core `FA(3)` contract; pair with `ksefuj` or official XSD tooling if you require exhaustive optional-element XSD validation.
- **No live NBP exchange-rate lookup:** Foreign-currency PLN breakdowns are checked for internal arithmetic consistency without external network calls.

## Frequently Asked Questions

- **Does `ksef-gate` replace `go-ksef-client`?** No. Use `ksef-gate` for zero-egress pre-flight validation and `go-ksef-client` for authenticated KSeF 2.0 submission.
- **Does `ksef-gate` handle `P_18A` split payment?** Yes—it enforces the `>= 15,000.00 PLN` MPP threshold.
- **Is `ksef-gate-mcp` safe for local coding agents?** Yes—it runs strictly over `stdio` JSON-RPC 2.0 with a `4 MiB` frame guard and zero external network egress.
- **Why exact `Decimal`?** Binary floats silently create 1-grosz discrepancies across mixed VAT rates.

## Sign-Off Criteria

- Confirm `ksef-gate validate` catches XXE, bad NIPs, rounding drift, and mismatched Offline24 QR hashes.
- Confirm zero third-party runtime dependencies in `pyproject.toml`.
- Confirm all cited URLs and KSeF 2.0 timeline dates remain accurate each release cycle.
- Re-run `pytest -q --repos ksef-gate` after any doc edit.
- Confirm zero taxpayer PII or production XML files exist in fixtures or docs.
- Confirm `ksef-gate-mcp` enforces the `4 MiB` frame guard cleanly.

## Implementation Comparison Notes

- **Namespace verification:** Explicitly checks `http://crd.gov.pl/wzor/2025/06/25/13775/` to reject stale `FA(2)` payloads immediately.
- **Zero-egress guarantee:** Unlike SaaS CTC gateways, `ksef-gate` never uploads invoices or NIPs to third-party servers.
- **Exact statutory weights:** Polish 10-digit NIP mod-11 weights `(6, 5, 7, 2, 3, 4, 5, 6, 7)` reject remainder `10` and all-zero numbers.
- **Environment isolation:** `KsefEnvironment.PROD`, `TEST`, and `DEMO` map strictly to official `qr*.ksef.mf.gov.pl` domains.

## Rollout Planning Summary

- **Large enterprises (`> PLN 200M`):** Mandatory issuance and universal receiving active since February 1, 2026.
- **Remaining VAT taxpayers:** Mandatory issuance active since April 1, 2026.
- **Micro-entrepreneurs (`<= PLN 10,000/month`):** Final rollout tier scheduled for January 1, 2027.
- **Offline24 contingency:** Generate verifiable KOD I QR URLs locally during outages and upload by the next business day.

## Adoption Checklist

- Pin `ksef-gate` version inside CI/CD pipelines for reproducible pre-flight validation.
- Enable `--strict` mode on production ERP export jobs.
- Pair `ksef-gate` with `alapierre/go-ksef-client` or an approved ERP connector for live transmission.
- Keep `ksef-gate-mcp` local on `stdio` transport for coding and compliance agents.
- Review official Ministry of Finance `FA(3)` schema updates quarterly.
- Verify `P_18A` split-payment flags on all invoices `>= 15,000.00 PLN`.
- Archive Offline24 QR outputs alongside raw XML bytes for audit readiness.
- Confirm zero real taxpayer NIPs appear in committed test fixtures.
- Re-check `validate_fa3_xml()` findings whenever business rules change.
- Validate JSON output schema compatibility before upgrading downstream automation.
- Maintain exact `Decimal` arithmetic throughout ERP invoice generation.
- Never bypass XXE (`<!DOCTYPE` / `<!ENTITY`) or `16 MiB` size guards.
- Document local environment configurations clearly for engineering onboarding.
- Track upstream `ksefuj` and `go-ksef-client` releases for ecosystem interoperability.
