# KAIN_OS — Project Governance
**Version:** 1.0-aurora | **Date:** 2026-11-14
**License:** Apache-2.0

---

## 1. Governance Model

KAIN_OS uses a **Benevolent Dictator For Now (BDFN)** model at inception, transitioning to a **Steering Committee** when the contributor base reaches critical mass.

### Phase 1 (Current): Founding Architect
- All architecture decisions made by the founding architect
- All decisions recorded in `DECISIONS.md`
- Community input accepted via Issues and Discussion board

### Phase 2 (≥10 regular contributors): Technical Steering Committee (TSC)
- 5-member TSC elected by contributors with ≥50 merged PRs
- TSC votes on: release schedule, major architectural changes, license changes, new subsystem acceptance
- Simple majority for normal decisions; 4/5 supermajority for license or governance changes

### Phase 3 (≥100 regular contributors): Foundation
- Transition to a foundation model (similar to Linux Foundation / Apache Foundation)
- Foundation board handles trademarks, legal, and infrastructure
- TSC retains technical authority

---

## 2. Contribution Process

### Developer Certificate of Origin (DCO)
All contributions must include:
```
Signed-off-by: Your Name <your@email.com>
```
This certifies you have the right to contribute the code per the [DCO 1.1](https://developercertificate.org/).

### Pull Request Requirements
1. **Target:** `main` branch for features; `release/vX.Y` for hotfixes
2. **Tests:** All new code must have tests. CI must be green.
3. **Evidence:** System-level changes need evidence in `/evidence/`
4. **Docs:** New features need documentation
5. **Review:** Minimum 1 maintainer approval (2 for security-sensitive changes)
6. **Commit style:** `type(scope): description` — e.g., `feat(security): add TOTP 2FA`

### Types
- `feat` — new feature
- `fix` — bug fix
- `sec` — security fix (may land faster)
- `docs` — documentation only
- `refactor` — no behavior change
- `test` — test only
- `ci` — CI/CD change
- `chore` — tooling, deps

---

## 3. Release Cadence

| Release Type | Frequency | Versioning |
|---|---|---|
| Patch / hotfix | As needed | vX.Y.Z |
| Minor | Quarterly (every 3 months) | vX.Y.0 |
| Major / Annual | Annual | vX.0.0 |
| LTS | Every 2 years | vX.0.0-LTS |

### Current Release Ladder
| Tag | Name | Status |
|---|---|---|
| v0.1.0-spark | R0 Spark | ✅ Released |
| v0.2.0-ember | R1 Ember | ✅ Released |
| v0.3.0-flame | R2 Flame | ✅ Released |
| v0.4.0-blaze | R3 Blaze | ✅ Released |
| v1.0.0-aurora | R4 Aurora (1.0 RC) | ✅ Released |
| v1.1.0 | R5 (planned) | PLANNED |

---

## 4. Security Disclosure Policy

1. **Report:** Email `security@kainos.dev` with subject `[SECURITY] Brief description`
2. **Encrypt:** Use the PGP key at `https://kainos.dev/.well-known/pgp-key.txt`
3. **Response SLA:** Acknowledge within 48 hours; initial assessment within 7 days
4. **CVE:** We will file a CVE for confirmed vulnerabilities affecting users
5. **Embargo:** Standard 90-day disclosure window (may be shortened for critical/active-exploit)
6. **Credit:** Reporter credited in `CHANGELOG.md` and security advisory unless anonymity requested

### Severity Classification
| Severity | Description | Target Fix |
|---|---|---|
| Critical | RCE, full sandbox escape, key disclosure | 7 days |
| High | Privilege escalation, auth bypass | 30 days |
| Medium | Data leakage, DoS | 90 days |
| Low | Hardening gaps | Next minor release |

---

## 5. Code of Conduct

KAIN_OS adopts the [Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/).

**Enforcement:** Report violations to `conduct@kainos.dev`. Maintainers will review within 7 days.

Consequences range from a warning to a permanent ban, proportional to severity.

---

## 6. License

All userspace code: **Apache-2.0**
Kernel integration patches: **GPL-2.0-only** (required by Linux kernel)

License exceptions (if any) are listed in `LICENSES/exceptions.md`.

No contributor agreement (CLA) is required beyond DCO sign-off. Apache-2.0 provides a patent grant.

---

## 7. Infrastructure

| Service | Provider | Notes |
|---|---|---|
| Source code | GitHub (kainos-dev/kain_os) | PLANNED |
| CI/CD | GitHub Actions | PLANNED |
| Package registry | kainos.dev/store | PLANNED |
| Docs site | kainos.dev | PLANNED |
| Matrix community | matrix.to/#/#kainos:matrix.org | PLANNED |
| Mailing list | lists.kainos.dev | PLANNED |

---

## 8. Decision Log

All architecture decisions are recorded in [`DECISIONS.md`](DECISIONS.md) with:
- Decision ID
- Date
- Options considered
- Chosen option and rationale
- Reversibility
