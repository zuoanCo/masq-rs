# Security Policy

## Supported versions

`masq-rs` is currently an early alpha. Security fixes are applied to the `main` branch; there are no long-term support branches yet.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub's private vulnerability reporting:

https://github.com/zuoanCo/masq-rs/security/advisories/new

Do **not** open a public issue for an exploitable security problem. Please include:

- affected version or commit;
- a minimal reproduction or proof of concept;
- impact and attack preconditions;
- any suggested mitigation or fix.

We aim to acknowledge reports within 3 business days and coordinate disclosure after a fix and advisory are ready. Please allow a reasonable remediation window before public disclosure.

## Automated security controls

| Control | Purpose |
| --- | --- |
| GitHub Secret Scanning + Push Protection | Blocks known secrets and provider patterns before they reach the repository |
| CodeQL for Rust | Static analysis for security issues in source code |
| `cargo-audit` | Checks the locked dependency graph against RustSec advisories |
| `cargo-deny` | Enforces allowed dependency licenses, bans wildcard requirements, and rejects unknown sources |
| Dependency Review | Blocks pull requests that introduce high-severity vulnerable dependencies |
| Dependabot | Proposes grouped Cargo and GitHub Actions updates; security updates are enabled |
| OpenSSF Scorecard | Reports supply-chain and repository security posture |
| Private vulnerability reporting | Provides a private channel for coordinated disclosure |

## Security invariants

- Project source forbids `unsafe` through Cargo lints.
- Untrusted network input must not cause panics on runtime paths.
- Network exchanges use explicit timeouts and bounded buffers.
- Upstream responses must match the request transaction ID and question.
- Unsupported configuration is surfaced explicitly rather than handled by silent fallback.

## Threat model notes

The daemon is intended to run on untrusted networks and process DNS packets from arbitrary clients and upstream servers. Areas that need especially careful review include:

- DNS message parsing and response construction;
- cache key correctness and cache-poisoning resistance;
- transaction IDs, source-port handling, and upstream response matching;
- configuration parsing, especially include files and path handling in future versions;
- privilege dropping, socket binding, and service hardening in future packaging;
- future DHCP lease state machines and network-facing option parsing.

Using Rust removes many memory-safety bug classes, but it does not eliminate logic bugs, denial-of-service risks, protocol confusion, configuration errors, or dependency supply-chain risk. Reports about any of those are welcome.
