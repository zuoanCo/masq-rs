# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Initial DNS MVP with DNS over UDP and TCP.
- Upstream forwarding with per-upstream timeout, failover, and response validation.
- Domain-specific upstream routing via `server=/domain/ip#port`.
- Local `address=` and `host-record=` rules with longest-suffix precedence.
- TTL-aware positive and SOA-backed negative cache with bounded eviction.
- EDNS(0) basic echo and isolation of option-bearing queries from the shared cache.
- dnsmasq-style configuration checker with warnings and `--strict` mode.
- Automated CI, CodeQL, dependency review, cargo-audit/cargo-deny, Dependabot, PR automation, release automation, and documentation media generation.
- Project governance, engineering standards, contribution guidelines, security policy, and support documentation.

### Changed

- Default listener is deliberately restricted to loopback (`127.0.0.1`).
- Default tracing filter includes both library and `masqd` binary log targets.

### Security

- Project source forbids `unsafe` via Cargo lints.
- Secret scanning push protection and private vulnerability reporting are enabled for the repository.
