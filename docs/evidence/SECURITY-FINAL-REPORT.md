# Final Dependency Security Audit Report (Wave P6.2 — Exam Studio v1.1.0)

- **Date:** `2026-12-09` (UTC `12:24Z`)
- **Branch / HEAD:** `release/v1.1.0-integration` (`c765a27`, tag `checkpoint-v1.1.0-pre-publication`)
- **Host / Runtime:** macOS `26.0.1` (`25A362`, `arm64`), Node `v24.22.3`
- **Owner:** `math-remediation` (Wave P6.2)
- **Prior Baseline Report:** [`SECURITY-DEPENDENCY-REPORT.md`](./SECURITY-DEPENDENCY-REPORT.md) (Wave F3.1 — historical record of `zod@3.25.76 → 4.6.7` upgrade)

---

## 1. Executive Summary — Risk Separation

| Layer | Command | Vulnerabilities | Status |
| --- | --- | --- | :---: |
| **Production Runtime (`dependencies`)** | `npm audit --omit=dev --json` | **`0`** (`0` critical, `0` high, `0` moderate, `0` low, `0` info; `19` prod deps) | **PASS** |
| **Development-Only (`devDependencies`)** | `npm audit --json` (delta vs prod) | **`4` package entries / `4` distinct GHSAs** (`2` critical, `0` high, `2` moderate, `0` low; `451` dev deps) | **OPEN (DEV-ONLY, MITIGATED)** |
| **Production Bundle (`dist/`) Reachability** | `rg -l "vitest\|tinypool\|@vitest/mocker\|@vitest/ui" dist/` | **`0` matching files** (`ZERO_REFS_IN_DIST`) | **UNREACHABLE (`false`)** |

- **No `npm audit fix --force` was executed.**
- **No `package.json` or `package-lock.json` changes were made in Wave P6.2** because production dependencies are already at **`0` vulnerabilities** and no non-breaking `vitest@3.x` patch exists (details in Section 4).

---

## 2. Production Runtime Risk (`0` Vulnerabilities)

- Direct runtime schema dependency `zod` is locked at **`4.6.7`** (`"zod": "^4.6.7"`), upgraded in commit `3284e9d` to remediate **`GHSA-mrhx-c7xc-m3w5`** (npm source `1243066`, high, CVSS `7.5`, `CWE-770`, affected `<4.6.6`).
- Transitive copy under Wrangler (`wrangler@4.172.0 > miniflare@5.20261207.0 > zod@4.6.6`, dev-only) is also on the patched `>=4.6.6` line.
- The intermediate Wave F3.1 Zod v4 typing note on `src/core/engine/packLoader.ts:168` (`ZodTypeDef`) was **resolved in commit `887922a`** and confirmed `0` errors via `npm run typecheck` at `c765a27`.
- Raw `npm audit --omit=dev --json` metadata:
  ```json
  {
    "vulnerabilities": { "info": 0, "low": 0, "moderate": 0, "high": 0, "critical": 0, "total": 0 },
    "dependencies": { "prod": 19, "dev": 451, "optional": 124, "peer": 8, "peerOptional": 0, "total": 481 }
  }
  ```

---

## 3. Development-Only Risk (`OPEN (DEV-ONLY, MITIGATED)`)

All `4` flagged package entries originate exclusively from the local Vitest `3.2.7` unit-test toolchain (`devDependencies`). None are imported by `src/` runtime entry points or Cloudflare `worker/index.ts`, and none are emitted into `dist/`.

### 3.1 Dependency Chains (`npm ls zod vitest @vitest/ui @vitest/mocker tinypool`)

```text
exam-studio@1.0.0
├─┬ @vitest/ui@3.2.7           (direct devDependency; only wired to "test:ui": "vitest --ui")
│ └── vitest@3.2.7 deduped
├─┬ vitest@3.2.7               (direct devDependency; used by "test" / "test:watch")
│ ├── @vitest/mocker@3.2.7     (transitive devDependency)
│ ├── @vitest/ui@3.2.7 deduped
│ └── tinypool@1.1.1           (transitive devDependency)
├─┬ wrangler@4.172.0           (direct devDependency)
│ ├─┬ @cloudflare/workers-utils@0.63.0
│ │ └── vitest@3.2.7 deduped invalid: "^4.1.0 || ^5.0.0"   (peer mismatch note only; does not affect wrangler deploy)
│ └─┬ miniflare@5.20261207.0
│   └── zod@4.6.6              (patched >=4.6.6)
└── zod@4.6.7                  (direct runtime dependency — patched >=4.6.6)
```

### 3.2 Distinct Advisory Inventory (from `npm audit --json`)

| GHSA ID (npm source) | CVE (in npm JSON) | Package (`installed`) | Direct / Chain | Severity | CVSS v3.1 | CWE | Affected Range | Trigger Condition | Local / CI Impact | In `dist/`? | Status |
| --- | --- | --- | --- | :---: | --- | --- | --- | --- | --- | :---: | --- |
| [`GHSA-5gmw-xhrv-c9v3`](https://github.com/advisories/GHSA-5gmw-xhrv-c9v3) (`1241260`) | None assigned in advisory JSON | `tinypool` (`1.1.1`) | Transitive via `vitest@3.2.7` | **critical** | Unscored (`0` / `null` in npm feed) | `CWE-1321` | `<=2.1.0` | Prototype pollution gadget in Tinypool worker options leading to RCE when attacker controls `Object.prototype` / worker option payload | Low — Vitest runs locally/CI solely against trusted repository test files (`pool: 'forks'`, `maxForks: 2`), never untrusted user input | **`false`** | **OPEN (DEV-ONLY, MITIGATED)** |
| [`GHSA-85c8-ppgw-ccpr`](https://github.com/advisories/GHSA-85c8-ppgw-ccpr) (`1241261`) | None assigned in advisory JSON | `tinypool` (`1.1.1`) | Transitive via `vitest@3.2.7` | **critical** | Unscored (`0` / `null` in npm feed) | `CWE-94`, `CWE-1321` | `<=2.1.2` | Prototype pollution gadget to RCE via Tinypool `run()` options when attacker controls prototype/task options | Low — no untrusted task payloads are ever executed by Tinypool | **`false`** | **OPEN (DEV-ONLY, MITIGATED)** |
| [`GHSA-82fw-gwwq-j7x9`](https://github.com/advisories/GHSA-82fw-gwwq-j7x9) (`1193683`, `1193684`) | None assigned in advisory JSON | `@vitest/mocker` (`3.2.7`), `vitest` (`3.2.7`) | Transitive (`@vitest/mocker`) + direct (`vitest`) | **moderate** | `5.9` (`AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N`) | `CWE-22` | `>=2.1.0 <4.1.11` | Path traversal / arbitrary file read via `@vitest/mocker` redirect mock when Vitest dev/API server is exposed to an attacker over a network interface | Low — `vitest run` exits immediately after local tests; no Vitest server is exposed to a network | **`false`** | **OPEN (DEV-ONLY, MITIGATED)** |
| [`GHSA-qxg6-89mg-rqv8`](https://github.com/advisories/GHSA-qxg6-89mg-rqv8) (`1242767`) | None assigned in advisory JSON | `@vitest/mocker` (`3.2.7`) | Transitive via `vitest@3.2.7` | **moderate** | `4.7` (`AV:N/AC:H/PR:N/UI:R/S:C/C:L/I:L/A:N`) | `CWE-94`, `CWE-116`, `CWE-306` | `>=2.1.0-beta.7 <4.1.12` | Code injection via unauthenticated manual mock registration against an exposed Vitest dev/browser/UI server (requires user interaction `UI:R`) | Low — requires an active reachable Vitest server + user interaction on an attacker-controlled page | **`false`** | **OPEN (DEV-ONLY, MITIGATED)** |

- **`@vitest/ui@3.2.7` (`moderate`, range `2.1.0-beta.1 - 4.1.10`):** Carries **no standalone advisory**; `npm audit` flags it strictly transitively because its peer/child dependency resolves to `vitest@3.2.7`. In this repository, `@vitest/ui` is **optional** — referenced only by `"test:ui": "vitest --ui"` (`package.json:18`), and unused by `npm test`, `npm run build`, `npm run validate:content`, or `vitest.config.ts`. Removing `@vitest/ui` alone would only reduce reported package nodes from `4` to `3` without clearing any of the `4` distinct GHSAs above.

---

## 4. Non-Breaking Patch Availability & Upgrade Rationale

Read-only registry lookup (`npm view <pkg> versions --json`, `2026-12-09`):

- **`vitest@3.x` latest (and final):** `3.2.7` (`3.2.0` .. `3.2.7`) — **NO non-breaking `3.x` patch exists.**
- **`vitest@4.x` latest:** `4.1.12` (1 semver-major jump; pins `@vitest/mocker@4.1.12`, drops direct `tinypool` dependency, supports `vite: ^6.0.0 || ^7.0.0 || ^8.0.0`, satisfies `wrangler`'s `@cloudflare/workers-utils@0.63.0` peer range `^4.1.0 || ^5.0.0`).
- **`vitest@5.x` latest (`npm audit` recommended fix):** `5.1.2` (2 semver-major jumps; supports `vite: ^6.4.0 || ^7.0.0 || ^8.0.0`).
- **`tinypool` latest:** `2.2.0` (installed `1.1.1`, semver-major incompatible with `vitest@3.2.7`'s range).
- **`@vitest/mocker` latest:** `5.1.2` (locked in lockstep with `vitest` version).

**Why `vitest` is NOT major-bumped during the v1.1.0 publication release:**
- Moving `vitest@3.2.7 → 5.1.2` (2 major versions) or `3.2.7 → 4.1.12` (1 major version) changes Vitest's pool configuration contract (`poolOptions.forks` in `vitest.config.ts:34-38`), mocking internals, and `jsdom` / `@testing-library/react` integration — introducing unnecessary test-infrastructure churn during a frozen production release with **`0` production runtime vulnerabilities**.
- Note: Do **not** force a `tinypool` override under `vitest@3.2.7` without upgrading `vitest`, as `tinypool@1.x → 2.x` is a breaking major change.

---

## 5. Active Mitigations & Post-Release Remediation Plan

### Mitigations (In Effect Now)
1. **Zero production exposure:** Static bundle `dist/` (deployed to Cloudflare Workers Static Assets) contains `0` references to `vitest`, `tinypool`, `@vitest/mocker`, or `@vitest/ui`. Cloudflare `worker/index.ts` handles unmatched paths only and imports zero npm packages.
2. **No network-exposed Vitest servers:** Never run `vitest --ui` or `vitest --api` bound to `0.0.0.0` or accessible from untrusted LAN/browser origins; invoke headless single-shot `npm test` (`vitest run`) only.
3. **Trusted inputs only:** Execute Vitest strictly on reviewed repository source and test files (never untrusted third-party inputs or unreviewed PRs without isolated ephemeral CI sandboxing).

### Recommended Post-Release Maintenance Ticket (`v1.1.1`)
- Upgrade `vitest` (and remove unused `@vitest/ui`, or bump in lockstep) in a dedicated PR to `vitest@^4.1.12` (minimum major clearing all 4 GHSAs **and** resolving `@cloudflare/workers-utils@0.63.0`'s peer warning) or `vitest@^5.1.2`, migrate `vitest.config.ts` `poolOptions.forks` to the updated top-level format, and re-run `npm run test` + `npm run typecheck` + `npm audit --json`.

---

## 6. Reproducible Verification Commands

```bash
# 1. Production runtime dependencies only (expected: exit 0, 0 vulnerabilities)
npm audit --omit=dev --json

# 2. Full dependency tree including devDependencies (expected: 4 dev-only package entries)
npm audit --json

# 3. Inspect resolved versions & dependency chains
npm ls zod vitest @vitest/ui @vitest/mocker tinypool

# 4. Confirm zero production bundle references in dist/
rg -l "vitest|tinypool|@vitest/mocker|@vitest/ui" dist/ || echo "ZERO_REFS_IN_DIST"

# 5. Confirm no non-breaking vitest 3.x release exists
npm view vitest versions --json
```
