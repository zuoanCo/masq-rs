# Contributing to masq-rs

Thanks for helping build a memory-safe, dnsmasq-compatible daemon.

By participating, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). Project decision-making is described in [GOVERNANCE.md](GOVERNANCE.md).

## Engineering standards

Read the [Engineering Standards](docs/engineering-standards.md) before making non-trivial changes. In short:

1. **Compatibility is a feature.** Match documented dnsmasq behavior for the supported configuration subset.
2. **Make gaps explicit.** Unsupported directives and unimplemented behavior produce warnings or errors — never silent fallbacks.
3. **Keep the security boundary small.** Project code forbids `unsafe` via Cargo lints. Use reviewed Rust crates instead of custom parsers or cryptographic primitives.
4. **Tests are mandatory.** Every behavior change needs a unit or integration test; bug fixes need a regression test; parser changes should consider fuzzing.
5. **No external network in tests.** Use local mock upstreams and deterministic fixtures.
6. **Document compatibility changes.** Update `README.md` and `docs/configuration.md` when supported behavior changes.

Architectural, safety-boundary, storage, or compatibility-semantic changes require an [ADR](docs/adr/README.md).

## Local quality gate

Run the complete gate before opening a pull request:

```bash
# Linux / macOS / WSL
./scripts/check.sh

# Windows PowerShell
.\scripts\check.ps1
```

The gate runs:

```bash
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features
cargo build --release --locked
python3 scripts/check_links.py
```

Additional local checks for dependency policy:

```bash
cargo deny --all-features --locked check
cargo audit
```

## Pull requests and commit style

- PR titles must follow Conventional Commits and are validated automatically:
  - `feat(dns): add cache eviction`
  - `fix(cache): clamp negative TTLs to SOA minimum`
  - `docs: update configuration reference`
  - `chore(deps): bump hickory-proto`
- Keep PRs focused. Separate refactors from behavior changes.
- Fill out the pull request template, including verification and security impact.
- Use squash merge after required checks pass.
- Do not force-push or rewrite protected `main` history.

Automation applied to pull requests:

- path-based labels (`area: dns`, `area: config`, `area: docs`, `dependencies`, `security`, etc.);
- Conventional Commits title validation and type labels;
- dependency review, CodeQL, cargo-audit, cargo-deny, and CI quality gates;
- Release Drafter categorization for release notes.

## Good first areas

- Add tests for configuration parser edge cases.
- Add compatibility fixtures based on public dnsmasq behavior.
- Improve negative caching and SOA TTL edge cases.
- Add fuzz targets for configuration and DNS packet handling.
- Implement DHCPv4 packet parsing and lease allocation behind well-tested pure-Rust modules.

## Reporting bugs

Use the repository issue forms and include:

- `masqd --version`;
- the smallest configuration file that reproduces the issue;
- the exact query or client command;
- expected and observed behavior;
- whether real dnsmasq behaves differently for the same input.

Security issues must follow [SECURITY.md](SECURITY.md) and must not be reported in public issues. General help expectations are described in [SUPPORT.md](SUPPORT.md).

## Regenerating README media

The hero graphics, architecture diagram, product tour MP4, and demo GIFs are generated from source with:

```bash
pip install pillow numpy imageio-ffmpeg
python scripts/render_media.py
```

Outputs are written to `docs/assets/` and `docs/assets/video/`. Keep generated asset changes in the same pull request as copy or layout changes that require them.
