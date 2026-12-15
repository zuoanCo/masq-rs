# Engineering Standards

This document defines the engineering rules for `masq-rs`. The goal is to keep the project safe to operate, easy to review, and credible as a compatibility-focused replacement for the dnsmasq core.

These rules are enforced by CI, dependency policy, code review, and project automation wherever possible.

## 1. Core principles

### 1.1 Compatibility before cleverness

- User-visible behavior follows documented dnsmasq behavior for the supported configuration subset.
- Compatibility gaps must be stated explicitly in `README.md`, `docs/configuration.md`, or the issue tracker.
- Unsupported directives produce warnings; `masqd check --strict` turns warnings into errors.
- New compatibility work must include a test, fixture, or reproducible dnsmasq comparison.

### 1.2 The security boundary is small

- Treat configuration files, DNS packets, upstream responses, EDNS options, and future DHCP packets as untrusted input.
- Project code must not contain `unsafe`; this is enforced by `[lints.rust] unsafe_code = "forbid"` in `Cargo.toml`.
- FFI additions, custom parsers, or cryptographic primitives require an Architecture Decision Record (ADR) explaining why a reviewed Rust crate is insufficient.
- Runtime code must not panic on malformed network input. No `unwrap()` or `expect()` on untrusted paths.
- Network exchanges require bounded buffers and explicit timeouts.
- Upstream replies must match the request transaction ID and question before being accepted.

### 1.3 Explicit failures over silent fallbacks

- Invalid values for supported directives fail with a line number.
- Missing upstreams return `SERVFAIL`; the daemon does not silently use an unintended resolver.
- Unsupported features are visible in warnings, documentation, and the roadmap.
- Security issues are reported privately through [SECURITY.md](../SECURITY.md).

### 1.4 Small, testable boundaries

- Keep parsing and protocol logic in pure functions or structs that can be tested without network access.
- Keep OS and Tokio I/O at the outer edges.
- Prefer explicit data structures over loosely structured strings or maps.
- Avoid hidden global state.

## 2. Rust conventions

- Edition: `2024`; declared MSRV: `1.85` (`rust-version` in `Cargo.toml`).
- Formatting is enforced with `rustfmt` and `rustfmt.toml`.
- Linting is enforced with `clippy --all-targets --all-features -- -D warnings`.
- `clippy.toml` sets `msrv = "1.85"` so suggestions do not require a newer compiler.
- Library code uses targeted error types (`thiserror`); the binary uses `anyhow` for top-level context.
- Logging uses `tracing`. Query logging is opt-in through `log-queries`.
- Do not commit secrets, real customer network captures, or private keys.

## 3. Testing standards

Run the full local gate before opening a pull request:

```bash
./scripts/check.sh        # Linux/macOS/WSL
.\scripts\check.ps1       # Windows PowerShell
```

Every change should satisfy these expectations:

| Change type | Required evidence |
| --- | --- |
| Pure logic or parser change | Unit tests for valid, invalid, and boundary inputs |
| DNS wire or network behavior | Integration test with local mock upstreams |
| Bug fix | Regression test that fails before the fix |
| dnsmasq compatibility claim | Fixture or differential comparison against real dnsmasq |
| Security-sensitive parser change | Negative tests and consideration of fuzzing |
| Performance claim | Reproducible benchmark or trace before/after |

Tests must not depend on the public internet or a live public resolver.

## 4. Configuration compatibility rules

Adding or changing a dnsmasq-style directive requires:

1. Parser implementation and line-aware error handling.
2. Unit tests for valid, invalid, repeated, and edge-case values.
3. An update to `docs/configuration.md`.
4. An update to the compatibility table in `README.md` when status changes.
5. A warning or explicit error when a related feature is not implemented.

## 5. Dependency policy

- Prefer the standard library and small, maintained crates.
- New dependencies must have a compatible license and a clear security/maintenance story.
- `deny.toml` enforces allowed licenses and rejects unknown registries or git sources.
- `cargo-audit` checks the locked dependency graph against RustSec advisories.
- Dependency Review runs on pull requests and blocks high-severity vulnerable additions.
- Dependabot proposes Cargo and GitHub Actions updates weekly.
- Do not add wildcard dependency requirements.

## 6. Pull request and commit standards

- PR titles follow Conventional Commits:
  `feat(dns): ...`, `fix(cache): ...`, `docs: ...`, `ci: ...`, `chore(deps): ...`.
- Keep pull requests focused. Separate refactors from behavior changes.
- Include tests, documentation updates, and security/operational impact in the PR template.
- Squash merge is the standard merge strategy; required CI checks must pass.
- Do not force-push or rewrite protected `main` history.

## 7. Release standards

- Releases follow Semantic Versioning and are prepared from the `main` branch.
- Release Drafter maintains categorized release notes from PR labels.
- Publishing a GitHub Release runs the native artifact workflow, which builds and attaches checksummed Linux, Windows, and macOS binaries.
- A release must not be published while required CI or security checks are failing.

## 8. Architecture decisions

Significant changes require an ADR in [`docs/adr/`](adr/README.md), including changes to:

- safety boundaries or FFI;
- public compatibility semantics;
- storage, caching, or lease persistence;
- protocol architecture or process model;
- supported platform policy.

## 9. Enforcement map

| Rule | Automated enforcement |
| --- | --- |
| Formatting and lint | `ci.yml` — `rustfmt`, `clippy -D warnings` |
| Unit/integration correctness | `ci.yml` — `cargo test --all-targets --all-features` |
| Release build integrity | `ci.yml` — `cargo build --release --locked` |
| Local documentation links | `ci.yml` — `scripts/check_links.py` |
| Workflow syntax and expressions | ci.yml — ctionlint |
| No project `unsafe` | `Cargo.toml` lints and Clippy |
| Dependency licenses/bans | `security.yml` — `cargo-deny` |
| Vulnerable dependencies | `security.yml` — `cargo-audit`, Dependency Review |
| Static security analysis | `security.yml` — CodeQL for Rust |
| Supply-chain posture | `scorecard.yml` — OpenSSF Scorecard |
| Dependency updates | Dependabot weekly grouped updates |
| PR title and type | `pr-automation.yml` — Conventional Commits validation and labels |
| Changed-area labels | `pr-automation.yml` + `.github/labeler.yml` |
| Release notes | `release-drafter.yml` |
| Release artifacts | `release.yml` — checksummed native binaries on publish |
| Inactive issue/PR hygiene | `stale.yml` |
| Broken external links | `links.yml` — weekly Lychee scan |

