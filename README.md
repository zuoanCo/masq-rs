<p align="center">
  <img src="docs/assets/hero-banner.png" alt="masq-rs — Memory-safe DNS infrastructure, built for dnsmasq compatibility" width="100%">
</p>

<p align="center">
  <a href="https://github.com/zuoanCo/masq-rs/actions/workflows/ci.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/zuoanCo/masq-rs/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI" alt="CI status">
  </a>  <a href="https://github.com/zuoanCo/masq-rs/actions/workflows/security.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/zuoanCo/masq-rs/security.yml?branch=main&style=for-the-badge&logo=github&logoColor=white&label=Security" alt="Security workflow status">
  </a>
  <a href="https://www.rust-lang.org/">
    <img src="https://img.shields.io/badge/Rust-1.85%2B-CE422B?style=for-the-badge&logo=rust&logoColor=white" alt="Rust 1.85+">
  </a>
  <a href="#license">
    <img src="https://img.shields.io/badge/License-MIT%20OR%20Apache--2.0-3EE6A8?style=for-the-badge" alt="MIT OR Apache-2.0 license">
  </a>
  <a href="#compatibility">
    <img src="https://img.shields.io/badge/Status-Early%20Alpha-FFB75E?style=for-the-badge" alt="Early alpha status">
  </a>
  <a href="https://github.com/zuoanCo/masq-rs/stargazers">
    <img src="https://img.shields.io/github/stars/zuoanCo/masq-rs?style=for-the-badge&logo=github&color=3EE6A8" alt="GitHub stars">
  </a>
</p>

<h1 align="center">masq-rs</h1>

<p align="center">
  <strong>A compatibility-focused Rust rewrite of the dnsmasq core.</strong><br>
  Secure DNS plumbing with familiar configuration, measurable parity, and an incremental path to DHCP.
</p>

<p align="center">
  <a href="#product-tour">Product tour</a> ·
  <a href="#feature-demo">Feature demo</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#compatibility">Compatibility</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#project-standards--automation">Standards &amp; automation</a> ·
  <a href="#contributing">Contributing</a>
</p>

> [!IMPORTANT]
> **Project status — early alpha.** The DNS MVP is functional, tested, and CI-verified. DHCPv4, DHCPv6/router advertisements, TFTP, DDNS, DNSSEC validation, and full dnsmasq configuration parity are not implemented yet. Compatibility gaps are tracked explicitly rather than hidden behind silent fallbacks.

## Product Tour

<p align="center">
  <a href="docs/assets/video/masq-rs-intro.mp4" title="Play the masq-rs product tour">
    <img src="docs/assets/video/masq-rs-intro-poster.png" alt="Play the 27.5-second masq-rs product tour video" width="94%">
  </a>
</p>

<p align="center">
  <a href="docs/assets/video/masq-rs-intro.mp4"><strong>▶ Watch the full 27.5-second product tour (MP4)</strong></a>
  &nbsp;·&nbsp;
  <a href="docs/assets/video/masq-rs-intro.gif"><strong>Open animated preview (GIF)</strong></a>
</p>

<details>
<summary><strong>Preview the tour inline (animated GIF, 3.6 MB)</strong></summary>
<br/>

<p align="center">
  <img src="docs/assets/video/masq-rs-intro.gif" alt="Animated masq-rs product tour: brand, motivation, live DNS demo, capabilities, architecture, and roadmap" width="92%">
</p>

</details>

| Time | Chapter | What you will see |
| --- | --- | --- |
| `00:00` | **Why masq-rs** | The risk boundary, compatibility-first design, and why Rust is used here |
| `00:08` | **Live DNS demo** | `masqd check`, server startup, and verified local DNS answers |
| `00:15` | **Platform capabilities** | Local authority, cache behavior, domain routing, transports, EDNS, operations |
| `00:20` | **Architecture** | Request flow from DNS client through policy/cache to upstream resolvers |
| `00:25` | **Roadmap** | Current DNS MVP, differential testing, and DHCPv4 direction |

## Feature Demo

<p align="center">
  <img src="docs/assets/video/dns-demo.gif" alt="Animated demo of masqd configuration checks, startup, and DNS query responses" width="90%">
</p>

<p align="center">
  <sub>Walks through the real <code>masqd</code> commands and verified local-rule responses. No external DNS is required.</sub>
</p>

The demo shows a complete local flow:

1. **Validate configuration** — `masqd check --config examples/masqd.conf` reports the effective listener, cache size, and local rules.
2. **Start the service** — `masqd run` listens for DNS over both UDP and TCP.
3. **Answer locally** — `address=` and `host-record=` rules return deterministic answers before any upstream lookup.
4. **Stay observable** — query logging, structured errors, and explicit unsupported-directive warnings make behavior inspectable.

## Why masq-rs

`dnsmasq` is one of the most widely deployed network daemons in the world. It runs on Linux servers, home routers, OpenWrt devices, and IoT appliances, where it handles DNS and DHCP traffic from untrusted clients. It is excellent, battle-tested C software — and that is exactly why a compatibility-focused Rust implementation is worth building.

> [!TIP]
> **Compatibility is the product.** The goal is not to rewrite code in Rust for its own sake. The goal is to replace a memory-unsafe network parser at the edge while preserving the operator's mental model.

| Pillar | What it means in practice |
| --- | --- |
| **Memory-safe by construction** | Zero `unsafe` in project code today. DNS packet handling goes through the safe APIs of [`hickory-proto`](https://crates.io/crates/hickory-proto). |
| **Compatibility-first** | dnsmasq-style directives, explicit warnings for unsupported options, `--strict` gates, and a roadmap built around differential parity tests. |
| **Incremental by design** | Ship a useful DNS MVP first, harden it against real dnsmasq behavior, then add DHCPv4 and companion protocols without a risky big-bang rewrite. |

The project succeeds only if it is boring to operate: **correct answers, predictable caching, clear failures, and measurable parity.**

## Features

| | | |
| --- | --- | --- |
| **DNS over UDP + TCP**<br>Concurrent request handling with Tokio and RFC 1035 two-byte TCP framing. | **Local authority**<br>Exact `host-record=` entries and suffix-matched `address=` rules with longest-suffix precedence. | **TTL-aware cache**<br>Positive answers, SOA-backed negative caching, TTL decrementing, and bounded eviction. |
| **Domain-specific routing**<br>`server=/corp.example/10.0.0.53#5353` with longest-suffix selection and round-robin upstream rotation. | **EDNS-aware caching**<br>Echoes EDNS presence and the DO bit; keeps option-bearing queries such as cookies or ECS out of shared cache. | **Operational controls**<br>`masqd check`, strict configuration gates, clear line-numbered errors, and query logging. |
| **Deterministic local rules**<br>IPv4/IPv6 `A`/`AAAA` answers, `/#/ip` wildcard support, and non-matching types answered locally as NODATA. | **Upstream resilience**<br>Per-upstream timeout, candidate failover, response identity/question validation, and clean TCP handling. | **Secure defaults**<br>Loopback-only listener by default, no silent upstream fallback, and no `unsafe` in project code. |

## Architecture

<p align="center">
  <img src="docs/assets/architecture.png" alt="masq-rs architecture: DNS clients connect to masqd, which contains local rules, TTL cache, domain router, config loader, and upstream forwarding" width="96%">
</p>

### Request lifecycle

1. **Load and validate** — `masqd` parses the dnsmasq-style configuration, reports unsupported directives, and fails on malformed values.
2. **Accept the query** — the DNS service receives a UDP datagram or a length-prefixed TCP message.
3. **Check local policy** — exact `host-record=` entries win first; `address=` rules follow longest-suffix precedence.
4. **Consult the cache** — positive and SOA-backed negative answers are served with decremented TTLs; client-specific EDNS queries bypass shared cache.
5. **Route or forward** — when not local or cached, the domain router chooses the longest matching upstream set, applies timeout/failover, validates the response, and caches it when safe.

### Module map

| Module | Responsibility |
| --- | --- |
| [`src/config.rs`](src/config.rs) | dnsmasq-style parser, validation, warnings, and strict-mode input |
| [`src/domain.rs`](src/domain.rs) | Normalized DNS names, label-boundary suffix matching, and name equality |
| [`src/cache.rs`](src/cache.rs) | Cache keys, positive/negative TTL policy, EDNS isolation, and eviction |
| [`src/dns.rs`](src/dns.rs) | UDP/TCP serving, local rules, upstream exchanges, and response construction |
| [`src/main.rs`](src/main.rs) | `masqd` CLI (`check`, `run`), logging, listeners, and clean shutdown |

## Quick Start

**Requirements:** stable Rust `1.85+`.

```bash
git clone https://github.com/zuoanCo/masq-rs.git
cd masq-rs

# Validate the example configuration
cargo run -- check --config examples/masqd.conf

# Start the DNS server on 127.0.0.1:5353
cargo run -- run --config examples/masqd.conf
```

Query it from another terminal:

```bash
dig @127.0.0.1 -p 5353 router.lan A
dig @127.0.0.1 -p 5353 www.example.test A
dig @127.0.0.1 -p 5353 example.com A
```

`examples/masqd.conf` binds to loopback on port `5353` so it can be tested without root privileges. For a real deployment, change `port` to `53` and add explicit `listen-address` entries for the interfaces you intend to serve.
### Troubleshooting the quick start

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `masqd check` warns about unsupported directives | The configuration uses dnsmasq options outside the supported subset | Remove them, or keep them knowingly; use `--strict` to make them fatal in CI |
| Non-local queries return `SERVFAIL` | No upstream resolver configured | Add `server=<ip>` or a domain-specific `server=/domain/<ip>` route |
| Startup fails with an address-in-use error | Another resolver (for example systemd-resolved or dnsmasq) owns the port | Change `port=` or stop the other service |
| `dig` times out | The daemon is not listening on the address or port being queried | Check `listen-address` and `port` (defaults to loopback `127.0.0.1:53`) |

## Configuration

`masq-rs` accepts a focused dnsmasq-style subset. Unsupported directives are reported as warnings; use `--strict` to make them fatal in CI or production gates.

```ini
listen-address=127.0.0.1
port=5353

no-resolv
server=1.1.1.1
server=1.0.0.1

cache-size=2048
local-ttl=60
log-queries

address=/example.test/192.0.2.10
host-record=router.lan,lan-gateway.lan,192.168.1.1,120

# Route a private suffix to a dedicated resolver:
# server=/corp.example/10.0.0.53#5353
```

See the full [Configuration Reference](docs/configuration.md) for syntax, matching precedence, cache and EDNS semantics, supported directives, and compatibility notes. Common deployment questions are answered in the [FAQ](docs/faq.md).

## Compatibility

Status snapshot for the current DNS MVP:

| Capability | Status | Notes |
| --- | --- | --- |
| DNS over UDP | ✅ Shipped | Concurrent request handling with Tokio |
| DNS over TCP | ✅ Shipped | Length-prefixed TCP serving; TCP clients forward over TCP |
| Upstream forwarding | ✅ Shipped | UDP/TCP upstreams, timeout, failover, and response validation |
| Domain-specific routing | ✅ Shipped | `server=/domain/ip#port`; longest suffix wins |
| Local `address=` rules | ✅ Shipped | IPv4/IPv6, suffix matching, `/#/ip` wildcard |
| Local `host-record=` entries | ✅ Shipped | Exact names, multiple names/IPs, optional TTL |
| Positive and negative cache | ✅ Shipped | SOA-backed negative TTLs, decrementing hits, bounded eviction |
| EDNS(0) | ✅ Basic | Presence and DO bit echo; no local DNSSEC validation |
| Configuration checker | ✅ Shipped | Warnings, line-aware errors, optional `--strict` |
| DHCPv4 | 🚧 Planned | Next major milestone (`v0.3.0 - DHCPv4`) |
| DHCPv6 / Router Advertisement | 🚧 Planned | After DHCPv4 |
| TFTP / DDNS | 🚧 Planned | Later compatibility work |
| Full dnsmasq parity | ⛔ Not a v0.1 goal | Compatibility matrix will grow deliberately |

## Roadmap

| Milestone | Focus | Status |
| --- | --- | --- |
| **M0 — Foundation** | Repository, CI, license, configuration model | ✅ Complete |
| **M1 — DNS MVP** | UDP/TCP server, cache, local rules, upstream routing, tests | ✅ Complete |
| **M2 — Compatibility hardening** | Differential dnsmasq harness, fuzzing, config includes, addn-hosts, parity matrix | 🚧 In progress |
| **M3 — DHCPv4** | Packet codec, deterministic lease allocator, state machine, persistent leases | ⏭ Next |
| **M4 — Dual-stack & protocols** | DHCPv6, router advertisements, TFTP, DDNS | 📋 Planned |
| **M5 — Deployment** | systemd unit, container image, OpenWrt packaging, metrics | 📋 Planned |

### Contribution-ready work

| Issue | Area | Labels |
| --- | --- | --- |
| [#1](https://github.com/zuoanCo/masq-rs/issues/1) | Differential test harness against real dnsmasq | `enhancement` · `help wanted` |
| [#2](https://github.com/zuoanCo/masq-rs/issues/2) | Fuzz config parsing and DNS packet handling | `enhancement` · `help wanted` |
| [#3](https://github.com/zuoanCo/masq-rs/issues/3) | `conf-file`, `conf-dir`, and `addn-hosts` | `good first issue` |
| [#4](https://github.com/zuoanCo/masq-rs/issues/4) | DHCPv4 packet codec and lease allocator | `help wanted` |
| [#5](https://github.com/zuoanCo/masq-rs/issues/5) | DHCPv4 server and persistent lease store | `enhancement` |
| [#6](https://github.com/zuoanCo/masq-rs/issues/6) | Container image and systemd unit examples | `good first issue` |

## Development & Quality

Run the full local quality gate with the project script:

```bash
./scripts/check.sh        # Linux / macOS / WSL
.\scripts\check.ps1       # Windows PowerShell
```

The gate runs formatting, Clippy, tests, a locked release build, and local documentation link validation. Full rules are in the [Engineering Standards](docs/engineering-standards.md).

| Quality gate | Current state |
| --- | --- |
| Unit and integration tests | **15 passing** — 11 unit + 4 integration |
| Formatting and lint | `rustfmt` clean; `clippy -D warnings` clean |
| Release build | Verified locally with `--locked` |
| Continuous integration | GitHub Actions on `main` and pull requests |
| Project `unsafe` | **0** in project code |

All integration tests use local mock upstreams and require no external DNS or internet access.

## Project Standards & Automation

| Lifecycle stage | Bot / workflow | What it enforces |
| --- | --- | --- |
| **Code quality** | [`ci.yml`](.github/workflows/ci.yml) | `rustfmt`, `clippy -D warnings`, unit/integration tests, locked release build, documentation links, and `actionlint` |
| **Security** | [`security.yml`](.github/workflows/security.yml) | CodeQL for Rust, `cargo-audit`, `cargo-deny`, and dependency review on pull requests |
| **Supply chain** | [`scorecard.yml`](.github/workflows/scorecard.yml), [Dependabot](.github/dependabot.yml) | OpenSSF Scorecard SARIF analysis and grouped weekly Cargo / Actions updates |
| **Pull request triage** | [`pr-automation.yml`](.github/workflows/pr-automation.yml) | Conventional Commits title validation, type labels, and path/area labels |
| **Release management** | [`release-drafter.yml`](.github/workflows/release-drafter.yml), [`release.yml`](.github/workflows/release.yml) | Categorized draft release notes and checksummed Linux, Windows, and macOS artifacts on publish |
| **Repository hygiene** | [`stale.yml`](.github/workflows/stale.yml), [`links.yml`](.github/workflows/links.yml) | Inactive issue/PR triage and weekly Markdown link checking |

### Project policies and governance

- [Engineering Standards](docs/engineering-standards.md) — safety boundaries, Rust conventions, testing rules, dependency policy, PR/release standards, and the enforcement map.
- [Governance](GOVERNANCE.md) and [ADR process](docs/adr/README.md) — maintainer responsibilities, decision making, and architecture records.
- [Code of Conduct](CODE_OF_CONDUCT.md), [Support](SUPPORT.md), and [Changelog](CHANGELOG.md).
- Repository controls: protected `main`, required CI checks, squash-only merges, automatic branch deletion, Dependabot security updates, secret scanning push protection, and private vulnerability reporting.

<details>
<summary><strong>Non-goals and design boundaries</strong></summary>
<br/>

- **No one-shot, line-by-line rewrite** of every dnsmasq feature.
- **No custom DNS parser or cryptographic primitive** when a well-reviewed Rust crate already exists.
- **No claim of security from language alone** — protocol state machines, access control, configuration semantics, and supply-chain risk still require tests, review, and fuzzing.
- **No silent behavior drift** — unsupported directives and unimplemented compatibility behavior are surfaced explicitly.

</details>

## Contributing

Contributions are welcome — especially compatibility fixtures, fuzzing, configuration parser coverage, and protocol edge cases.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md).
2. Pick an issue from the [issue tracker](https://github.com/zuoanCo/masq-rs/issues) or open a focused proposal.
3. Include a reproducible test or a clear dnsmasq comparison when claiming compatibility.
4. Run the full quality gate before opening a pull request.

Security issues must follow [SECURITY.md](SECURITY.md) and should not be reported in public issues.

## License

Licensed under either of:

- Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE))
- MIT license ([LICENSE-MIT](LICENSE-MIT))

at your option.

<p align="center">
  <sub>Built with Rust · DNS protocol support via hickory-proto · Designed for measurable dnsmasq compatibility</sub>
</p>







