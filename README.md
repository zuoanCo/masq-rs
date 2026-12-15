# masq-rs

**A memory-safe, dnsmasq-compatible DNS/DHCP daemon in Rust.**

[![CI](https://github.com/zuoanCo/masq-rs/actions/workflows/ci.yml/badge.svg)](https://github.com/zuoanCo/masq-rs/actions/workflows/ci.yml)
[![License: MIT OR Apache-2.0](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)

> **Status:** early alpha. The DNS MVP works and is covered by automated tests. DHCP, IPv6 router advertisements, TFTP, DNSSEC validation, and full dnsmasq configuration parity are not implemented yet.

## Why this project exists

`dnsmasq` is one of the most widely deployed network daemons in the world: it runs on Linux servers, home routers, OpenWrt devices, and IoT appliances, where it handles DNS and DHCP traffic from untrusted clients. It is an excellent, battle-tested piece of C software—and that is exactly why a compatibility-focused Rust implementation is worth building.

`masq-rs` is not a line-by-line translation. It is aiming to become a practical drop-in replacement for the **common dnsmasq deployment profile**:

- keep familiar dnsmasq-style configuration and operational behavior;
- replace memory-unsafe packet parsing and daemon code with Rust;
- allow incremental, measurable migration instead of a risky big-bang rewrite;
- make every compatibility gap explicit and testable.

The project succeeds only if it is boring to operate: correct answers, predictable caching, clear failures, and tests that compare behavior against real `dnsmasq`.

## What works today

| Area | Status | Notes |
| --- | --- | --- |
| DNS over UDP | ✅ Implemented | Concurrent request handling with Tokio |
| DNS over TCP | ✅ Implemented | RFC 1035 two-byte length framing; upstream TCP forwarding |
| Upstream forwarding | ✅ Implemented | UDP client → UDP upstream; TCP client → TCP upstream; per-server timeout and failover |
| Domain-specific upstream routing | ✅ Implemented | `server=/corp.example/10.0.0.53#5353`; longest suffix wins |
| Local `address=` rules | ✅ Implemented | IPv4/IPv6 `A`/`AAAA` answers, longest suffix wins, wildcard `/#/ip` |
| Local `host-record=` entries | ✅ Implemented | Exact host names, multiple names/IPs, optional TTL |
| DNS cache | ✅ Implemented | Positive and RFC 2308-style negative caching, TTL adjustment, bounded eviction |
| EDNS(0) | ✅ Basic | Echoes EDNS presence and DO bit; does not validate DNSSEC |
| Configuration checker | ✅ Implemented | `masqd check --config ...`, warnings, optional `--strict` |
| DHCPv4 | 🚧 Planned | Next major milestone |
| DHCPv6 / Router Advertisement | 🚧 Planned | After DHCPv4 |
| TFTP / DDNS | 🚧 Planned | Later compatibility work |
| DNSSEC validation | ⛔ Not planned for v0.1 | Forwarding DO/CD bits works; local validation needs a dedicated design |
| Full dnsmasq parity | ⛔ Not a v0.1 goal | Compatibility matrix will grow deliberately |

## Quick start

Requirements: a recent stable Rust toolchain.

```bash
# Validate the example configuration
cargo run -- check --config examples/masqd.conf

# Start the server on 127.0.0.1:5353
cargo run -- run --config examples/masqd.conf
```

In another terminal:

```bash
dig @127.0.0.1 -p 5353 router.lan A
dig @127.0.0.1 -p 5353 www.example.test A
dig @127.0.0.1 -p 5353 example.com A
```

`examples/masqd.conf` binds to loopback on port `5353` so it can be tested without root privileges. Change `port` to `53` and add the appropriate `listen-address` lines for a real deployment.

## Configuration

The parser intentionally accepts a small, documented **dnsmasq-style** subset. Unsupported directives produce warnings instead of being silently ignored. Use `--strict` to turn warnings into errors in CI or production checks.

| Directive | Example | Status |
| --- | --- | --- |
| `listen-address=<ip>` | `listen-address=127.0.0.1` | Supported; repeatable. Default is loopback only. |
| `port=<port>` | `port=5353` | Supported; default `53`. |
| `server=<ip>[#<port>]` | `server=1.1.1.1#53` | Supported; default upstream, repeatable. |
| `server=/<domain>/<ip>[#<port>]` | `server=/corp.example/10.0.0.53#5353` | Supported; repeatable, longest matching suffix wins. |
| `no-resolv` | `no-resolv` | Accepted; this project does not read `/etc/resolv.conf` yet. |
| `address=/<domain>/<ip>` | `address=/example.test/192.0.2.10` | Supported; IPv4 or IPv6. `/#/ip` acts as a wildcard. |
| `host-record=<names>,<ips>[,<ttl>]` | `host-record=router.lan,192.168.1.1,120` | Supported; multiple host names and IPs are accepted. |
| `cache-size=<entries>` | `cache-size=2048` | Supported; `0` disables caching. |
| `local-ttl=<seconds>` | `local-ttl=60` | Supported; default `0`, matching dnsmasq's local-record default. |
| `log-queries` | `log-queries` | Supported. |
| `upstream-timeout-ms=<ms>` | `upstream-timeout-ms=2000` | Project extension; range `50..=30000`. |

Configuration notes:

- Full-line comments begin with `#`. Inline `#` characters are significant because dnsmasq uses `#` for upstream ports (`10.0.0.53#5353`).
- The default listener is `127.0.0.1:53`. This is a deliberate safety choice; pass `listen-address` explicitly to expose a public or LAN interface.
- `server=/domain/...` entries select the most specific matching domain, then rotate across that domain's upstreams. Default upstreams are used when no domain rule matches.
- IPv6 upstreams can be written as `server=[2001:db8::1]#5353`.
- Unsupported directives such as `dhcp-range` or `conf-dir` are reported as warnings for now. See the roadmap below.

## Architecture

```text
config file
    │
    ▼
config.rs ──► validated Config + warnings
                │
                ▼
            dns.rs: DnsService
             ├── local host-record / address rules
             ├── cache.rs: TTL-aware, bounded answer cache
             └── upstream forwarding (UDP/TCP, domain routing)
```

- `src/config.rs` — dnsmasq-style parser and validation.
- `src/domain.rs` — normalized DNS name comparisons and suffix matching.
- `src/cache.rs` — cache keys, TTL handling, negative caching, bounded eviction.
- `src/dns.rs` — UDP/TCP server, local rules, forwarding, response construction.
- `src/main.rs` — `masqd` CLI (`check`, `run`) and shutdown handling.

No `unsafe` is used in the project today. All packet handling goes through the safe APIs of [`hickory-proto`](https://crates.io/crates/hickory-proto).

## Development and validation

```bash
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features
```

The test suite currently contains 15 tests covering configuration parsing, domain matching, cache behavior, static records, EDNS, domain-specific upstream routing, UDP forwarding/caching, and TCP length-prefixed framing. Tests use local mock upstreams and do not require internet access.

## Roadmap

- **M0 — Foundation:** repository, CI, license, configuration model. ✅
- **M1 — DNS MVP:** UDP/TCP server, caching, local rules, upstream routing, tests. ✅
- **M2 — Compatibility hardening:** differential tests against real `dnsmasq`, fuzzing, clearer parity matrix, `addn-hosts` inputs and config includes, query/control tooling, packaging.
- **M3 — DHCPv4:** range allocation, DISCOVER/OFFER/REQUEST/ACK/NAK, lease persistence, options, renewal, conflict handling.
- **M4 — Dual-stack and companion protocols:** DHCPv6, router advertisements, TFTP, DDNS.
- **M5 — Deployment:** systemd unit, container image, OpenWrt packaging, metrics and operational diagnostics.

See the [open issues](https://github.com/zuoanCo/masq-rs/issues) for concrete work items. High-value first contributions are compatibility tests, fuzz harnesses, config parser coverage, and protocol edge cases.

## Non-goals for now

- A one-shot, line-by-line rewrite of every dnsmasq feature.
- Replacing the Linux kernel's networking stack or acting as a home-router firmware.
- Claiming security from the language alone: protocol state machines, path handling, access control, and configuration semantics still require tests, review, and fuzzing.
- Building a custom DNS parser or cryptographic primitive when a well-reviewed Rust crate already exists.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Compatibility work should include a reproducible test or a clear explanation of which dnsmasq behavior is being matched.

## Security

Please do not open public issues for suspected vulnerabilities. See [SECURITY.md](SECURITY.md) for the reporting process.

## License

Licensed under either of

- Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE))
- MIT license ([LICENSE-MIT](LICENSE-MIT))

at your option.

