# Commercial License & Community Grant (`LICENSE-COMMERCIAL.md`)

**Copyright (c) 2026 Serhii Kupriienko (`ksef-fa3-xml-gate`). All rights reserved.**

This repository operates under an **Open-Core Dual-Contour Model** combining an open-source core (**`Apache-2.0`**, [`LICENSE`](LICENSE)) with a commercial **Common Paper Software License Agreement (Version 1.0)** Cover Page and RegTech Additional Conditions (`$189/mo` Enterprise tier).

---

## 1. Permanently Open-Source Core (`Apache-2.0`)

The following core components remain permanently free and open-source under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)), including for distribution via **PyPI** and open-source CI pipelines:

- Local CLI commands (`ksef-fa3-xml-gate validate`, `nip`, `qr-build`, `qr-verify`, `healthcheck`)
- Stateless KSeF 2.0 FA(3) XML validator, Polish NIP mod-11 checksum engine, and `P_13..P_15` VAT arithmetic verifier
- Offline24 KOD I QR payload builder and verifier

---

## 2. Common Paper Software License Agreement (v1.0) — Cover Page & Commercial Tiers

For all commercial, enterprise, and Control Plane usage outside Section 1, this document serves as the **Cover Page** incorporating by reference the **Common Paper Software License Agreement Standard Terms Version 1.0** (`https://commonpaper.com/standards/software-license-agreement/1.0/`, the *"Standard Terms"*). In the event of any conflict, this Cover Page and the Additional Conditions in Section 3 prevail over the Standard Terms.

### 2.1 Community Seed Grant (`$0/mo`, `< 200` Employees — Free)
Licensor grants a **no-cost Community Seed License** for self-hosted internal use of `ksef-fa3-xml-gate-mcp` (`KSEF_GATE_ENFORCE_LICENSE=0`) exclusively to:
1. Individual developers, open-source maintainers, and non-profit academic researchers; OR
2. Commercial organizations that, together with all corporate affiliates, employ **strictly fewer than 200 employees** (`< 200` total headcount) AND generate **less than $10M USD** in annual gross revenue, provided the deployment is for internal engineering/compliance use only and is **not** resold as a hosted SaaS, MSP, or multi-tenant e-invoicing gateway.

### 2.2 Commercial Enterprise Subscription (`$189.00/mo` per Workspace / Gateway)
A paid commercial subscription (**`$189.00/month` per workspace/gateway**, with an active `ksef_gate_live_...` key when `KSEF_GATE_ENFORCE_LICENSE=1`) is **mandatory** where ANY of the following applies:
1. **200+ Employee Threshold:** Customer (including parent, subsidiary, or affiliated entities) has **200 or more employees** (`>= 200`) or **`>= $10M USD`** annual gross revenue.
2. **Production KSeF 2.0 Pre-Submission & Managed MCP Governance:** Production use of automated MCP server gating (`ksef-fa3-xml-gate-mcp`) across ERP/accounting pipelines or multi-entity Polish VAT groups.
3. **Commercial Multi-Tenant / Managed Hosting:** Offering `ksef-fa3-xml-gate` validation or MCP tools to third parties as a hosted SaaS or embedded e-invoicing service.

### 2.3 General Cap Amount (Limitation of Liability)
To the maximum extent permitted by applicable law, Licensor's total cumulative liability arising out of or relating to this Agreement or the Software shall not exceed the **General Cap Amount**, equal to **100% of the subscription fees actually paid by Customer in the twelve (12) months immediately preceding the event giving rise to liability** (or **$100.00 USD** aggregate for `$0` Community Seed or evaluation use).

---

## 3. Additional Conditions (RegTech Non-Reliance & `"AS IS"` Disclaimer)

1. **Technical Pre-Flight Aid Only (No Tax or Legal Advice):** `ksef-fa3-xml-gate` is an automated technical linter and pre-flight validation utility. A passing report (`valid: true`) does **not** constitute Polish tax, accounting, or legal advice, nor does it guarantee acceptance by the Ministry of Finance (Ministerstwo Finansow) KSeF 2.0 production API.
2. **Warranty Disclaimer (`"AS IS"`):** THE SOFTWARE AND VALIDATION RULES ARE PROVIDED **`"AS IS"`** AND `"AS AVAILABLE"` WITHOUT WARRANTIES OF ANY KIND, EXPRESS OR IMPLIED.
3. **Exclusion of Tax Penalties & Consequential Damages:** IN NO EVENT SHALL LICENSOR BE LIABLE FOR ANY **TAX PENALTIES, KSeF REJECTIONS, VAT DISALLOWANCES, LOST PROFITS, OR INDIRECT, INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES**, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGES.
