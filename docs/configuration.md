# Configuration Reference

`masqd` accepts a deliberately small, documented subset of dnsmasq-style configuration. The parser is designed to fail loudly for malformed supported directives and to warn explicitly about directives that are not implemented yet.

Use `masqd check` before deploying a configuration:

```bash
cargo run -- check --config examples/masqd.conf
cargo run -- check --config examples/masqd.conf --strict
```

`--strict` turns unsupported-directive warnings into errors, which is recommended in CI and production change gates.

## Supported directives

| Directive | Example | Behavior |
| --- | --- | --- |
| `listen-address=<ip>` | `listen-address=127.0.0.1` | Repeatable. Defaults to loopback only (`127.0.0.1`). |
| `port=<port>` | `port=5353` | DNS listener port. Defaults to `53`; must be non-zero. |
| `server=<ip>[#<port>]` | `server=1.1.1.1#53` | Default upstream resolver. Repeatable, with round-robin rotation. |
| `server=/<domain>/<ip>[#<port>]` | `server=/corp.example/10.0.0.53#5353` | Domain-specific upstream resolver. Most-specific suffix wins. |
| `no-resolv` | `no-resolv` | Accepted for compatibility; `/etc/resolv.conf` is not read yet. |
| `address=/<domain>/<ip>` | `address=/example.test/192.0.2.10` | Local IPv4/IPv6 A/AAAA answer for a domain and its subdomains. `/#/ip` is a wildcard. |
| `host-record=<names>,<ips>[,<ttl>]` | `host-record=router.lan,192.168.1.1,120` | Exact-match host record. Supports multiple names, multiple IPs, and an optional TTL. |
| `cache-size=<entries>` | `cache-size=2048` | Maximum cache entries. `0` disables caching. Default is `150`. |
| `local-ttl=<seconds>` | `local-ttl=60` | TTL for local rules without an explicit TTL. Default is `0`, matching dnsmasq's local-record default. |
| `log-queries` | `log-queries` | Enables per-query logging. `log-queries=extra` is accepted as a compatibility alias. |
| `upstream-timeout-ms=<ms>` | `upstream-timeout-ms=2000` | Project extension. Per-upstream exchange timeout in the range `50..=30000`; default `2000`. |

## Semantics worth knowing

### Listener safety

The default listener is `127.0.0.1:53`. This is a deliberate safety divergence from deployments that listen on every interface. To expose the daemon on a LAN or public interface, add an explicit `listen-address` line.

### Upstream routing

- A plain `server=...` entry adds a default upstream.
- A `server=/domain/...` entry adds a domain-specific upstream.
- When several suffixes match a name, the longest matching suffix wins.
- Multiple upstreams for the same selected suffix are rotated round-robin.
- If no domain-specific rule matches, default upstreams are used.
- If no upstream is configured, non-local queries return `SERVFAIL` rather than falling back silently.

IPv6 upstreams can be written as `server=[2001:db8::1]#5353`.

### Local answers

- `host-record=` matches exact normalized host names only.
- `address=/domain/ip` matches the domain itself and all subdomains, respecting label boundaries (`example.test` does not match `notexample.test`).
- Longer `address=` suffixes take precedence over shorter ones.
- Local rules work for `A` and `AAAA`; other query types receive an empty `NOERROR` response for a matched rule instead of leaking to an upstream.

### Caching and EDNS

- Positive answers are cached using the minimum answer TTL.
- Negative answers are cached when a valid SOA record is present, using the RFC 2308 minimum of the SOA TTL and SOA minimum field.
- TTLs are decremented when serving a cache hit.
- Cache entries are bounded and evict the soonest-expiring entry when full.
- Requests carrying EDNS options (for example cookies or client subnet) are not placed in the shared cache because those options can change the correct answer per client.
- EDNS presence and the DO bit are echoed in locally generated responses. DNSSEC validation is not implemented yet.

### Comments and syntax

- Full-line comments begin with `#`.
- Inline `#` characters are significant because dnsmasq uses `#` for upstream ports (`10.0.0.53#5353`).
- Empty lines are ignored.
- Whitespace around `=` and values is trimmed.
- Malformed values for supported directives produce a line-numbered configuration error.
- Unsupported directives produce warnings and are reported by `masqd check`.

## Example configuration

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

# Forward a private suffix to a dedicated resolver:
# server=/corp.example/10.0.0.53#5353
```

This file is available at [`examples/masqd.conf`](../examples/masqd.conf).

## Compatibility roadmap

File-based includes and hosts files are tracked in [issue #3](https://github.com/zuoanCo/masq-rs/issues/3). DHCPv4 directives, DHCPv4 packet handling, and persistent leases are tracked in the `v0.3.0 - DHCPv4` milestone.

Until then, unsupported directives are intentionally surfaced as warnings instead of being ignored silently.
