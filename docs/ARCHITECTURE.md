# Architecture — ksef-gate

## Overview

`ksef-gate` validates Polish KSeF 2.0 `FA(3)` XML invoices locally with zero third-party runtime dependencies, covering XXE guards, NIP mod-11 checksums, exact-`Decimal` VAT reconciliation, and Offline24 KOD I QR verification.

```text
  FA(3) XML -> XXE & 16 MiB Guard -> NIP Mod-11 -> Decimal VAT (P_13..P_15) -> Offline24 QR
```

## Components

| Component | Responsibility |
| :--- | :--- |
| XXE & Size Guard | Rejects `<!DOCTYPE`/`<!ENTITY` and payloads `> 16 MiB` before `ElementTree` |
| FA(3) Schema Gate | Verifies `http://crd.gov.pl/wzor/2025/06/25/13775/` namespace and required elements |
| NIP Mod-11 Engine | Statutory weights `(6, 5, 7, 2, 3, 4, 5, 6, 7)` mod 11 |
| Decimal VAT Engine | Reconciles `P_13_1..P_13_11`, `P_14_1..P_14_5`, `P_15`, and `P_18A` MPP (`>= 15,000.00 PLN`) |
| MCP Server | 5 tools over stdio JSON-RPC 2.0 (`4 MiB` frame guard) |

## FMEA Table

| Failure Mode | Severity | Occurrence | Detection | Mitigation |
| :--- | :---: | :---: | :---: | :--- |
| 1-grosz `P_13..P_15` rounding drift | 8 | 5 | 2 | Exact `Decimal` arithmetic reconciliation |
| Invalid NIP checksum | 7 | 4 | 2 | Statutory mod-11 rejecting remainder `10` and all-zero NIPs |
| Malformed Offline24 QR hash | 8 | 3 | 2 | Exact `Base64URL(SHA-256(xml_bytes))` verification |

## System Topology & Dual-Plane Pipeline

```text
+-----------------------+     +----------------------------+     +-----------------------+
|  Input Payload / CLI  | --> |  Validation & Parsing      | --> |  Structured Receipt   |
|  Files / stdin / MCP  |     |  Deterministic Gate Rules  |     |  JSON / SARIF / Exit  |
+-----------------------+     +----------------------------+     +-----------------------+
                                           |
  -> Deterministic Pure-Python Engine (stdlib-first)
                                           v
                              +----------------------------+
                              |  Evidence & Audit Output   |
                              |  Zero Implicit Side-Effect |
                              +----------------------------+
```

## Module Layout

- `docs/` — Repository module directory.
- `examples/` — Repository module directory.
- `scripts/` — Repository module directory.
- `src/` — Repository module directory.
- `tests/` — Repository module directory.

## Execution Flow & Invariants

1. **Deterministic Input Normalization:** Every input payload is normalized prior to evaluation so repeated runs produce identical digests and exit codes.
2. **Local-First Execution Boundary:** Core checks run offline in CI/CD without mandatory external cloud API calls or hidden network egress.
3. **Explicit Exit-Code Contract:** Exit `0` indicates conformance; non-zero exits signal actionable rule violations or malformed input.
4. **Read-Only Audit Default:** Inspection and validation commands never mutate source artifacts in place unless an explicit write flag is passed.
5. **Bounded Output Budget:** Machine-facing CLI/MCP payloads respect deterministic character ceilings suitable for agent hook consumption.
6. **Zero Implicit Secrets:** Reports redact or omit sensitive credential material from diagnostic output.
7. **Schema & Spec Alignment:** Behavioral rules mirror `docs/spec.md` (where present) and `README.md` CLI/API contracts.
8. **Fallback Parity:** Optional accelerated backends maintain exact behavioral parity with the pure-Python path.

## AIAG-VDA FMEA Failure Mode Matrix

| Failure Mode | Potential Effect | Severity | Occurrence | Detection | Mitigation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Malformed input payload | Crash or ambiguous exit code | High | Medium | High | Strict schema/type validation before rule evaluation |
| Rule drift between docs and code | False pass or false fail in CI | High | Low | Medium | Automated test suite + `docs/spec.md` alignment |
| Silent truncation of diagnostic output | Hidden critical violation | High | Low | High | Deterministic bounded summaries with explicit counts |
| Non-deterministic ordering of findings | Flaky diffs in PR checks | Medium | Low | High | Stable sorted output keys and deterministic hashing |
| Missing optional accelerator binary | Broken local/CI invocation | Medium | Medium | High | Automatic pure-Python fallback path |
| Misuse outside domain scope | Over-trusting static checks | Medium | Medium | Medium | Explicit `When NOT to Use` section in `README.md` |
| Unbounded input size / DoS | Excessive CPU or RAM usage | High | Low | Medium | Streaming or bounded size guards on input files |
| Stale rule catalog / standard edition | Regulatory or policy mismatch | High | Medium | Medium | Versioned catalog metadata & `CHANGELOG.md` tracking |

## Performance & Operational Notes

- **Cold Start:** Designed for fast single-invocation CLI execution inside pre-commit hooks and CI runners.
- **Memory Profile:** Bounded memory footprint proportional to the active input artifact size.
- **Concurrency:** Stateless per-invocation checks can run safely in parallel across disjoint files or repositories.
- **Observability:** Structured JSON / SARIF outputs integrate cleanly with GitHub Code Scanning and automated release gates.

## Verification Gates

Run the repository's native test and static-check toolchain before releasing:

```bash
# Example verification sequence (adapt to repo extras)
pytest -q
ruff check .
```

- Confirm `README.md`, `docs/ARCHITECTURE.md`, and `docs/COMPETITIVE_RESEARCH.md` agree on CLI flags and scope.
- Confirm no secrets, private tokens, or unredacted customer payloads exist in fixtures or examples.
- Track `ksef-gate` (business track) license compliance per `LICENSE` and any commercial companion terms.
