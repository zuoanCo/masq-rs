# ADR-0001: Compatibility-first incremental Rust rewrite

- Status: Accepted
- Date: 2026-12-15
- Owners: @zuoanCo
- Related: #1, #3, #4, #5

## Context

`dnsmasq` is a widely deployed C daemon that processes untrusted DNS and DHCP traffic. A full clean-room rewrite of every feature at once would create a large compatibility gap, a high regression risk, and a long period without useful output.

The project needs a safer implementation path that still respects existing operator knowledge and configurations.

## Decision

`masq-rs` uses an incremental, compatibility-first rewrite strategy:

1. Implement a documented subset of dnsmasq-style configuration and behavior.
2. Make unsupported directives explicit warnings, with `--strict` available for enforcement.
3. Verify compatibility with tests, fixtures, fuzzing, and differential comparisons against real dnsmasq.
4. Keep protocol parsing in safe Rust, with `unsafe` forbidden in project code.
5. Expand milestones in this order: DNS MVP, compatibility hardening, DHCPv4, dual-stack/companion protocols, deployment.

## Alternatives considered

- **Line-by-line C-to-Rust translation:** rejected because it preserves poor boundaries and delays a usable, testable product.
- **Big-bang full dnsmasq replacement:** rejected because the feature surface and compatibility risk are too large.
- **Keep C dnsmasq and add Rust wrappers:** rejected as the primary strategy because the untrusted packet-handling core would remain memory-unsafe.

## Consequences

### Positive

- The project becomes useful early and grows through measurable steps.
- Compatibility gaps are visible and testable.
- Security improvements can be reviewed at module boundaries.

### Negative / trade-offs

- The compatibility matrix is incomplete for early releases.
- Some dnsmasq configurations will require migration or additional implementation work.
- Maintaining explicit warnings and parity tests adds engineering overhead.

## Enforcement

- `docs/engineering-standards.md` defines review and test requirements.
- `Cargo.toml` forbids `unsafe` in project code.
- GitHub issue #1 tracks the differential dnsmasq harness.
- Release notes and the compatibility table in `README.md` must state the current scope.
