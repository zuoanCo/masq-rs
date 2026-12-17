# FAQ

Short answers to questions that come up while deploying or evaluating `masq-rs`.
For directive-level details see the [Configuration Reference](configuration.md).

## Is this a drop-in replacement for dnsmasq yet?

Not yet. The current release is a DNS MVP: UDP/TCP serving, local rules, caching,
upstream forwarding, domain routing, and a configuration checker. DHCPv4, DHCPv6,
router advertisements, TFTP, DDNS, and DNSSEC validation are planned or not
implemented. Unsupported directives are reported as warnings instead of being
silently ignored.

## Why does it only listen on 127.0.0.1 by default?

That is a deliberate safety divergence from dnsmasq deployments that listen on
every interface. Add explicit `listen-address=` entries (and usually
`port=53`) to serve a LAN or public interface.

## Does it read /etc/resolv.conf?

Not yet. `no-resolv` is accepted for compatibility, but system resolvers are not
imported automatically. Configure upstreams explicitly with `server=` lines.

## Why do non-local queries return SERVFAIL?

When no upstream resolver is configured, `masq-rs` returns `SERVFAIL` instead of
falling back to some implicit resolver. Add a default `server=<ip>` entry or a
domain-specific `server=/domain/<ip>` route.

## Do address= rules match subdomains?

Yes. `address=/example.test/192.0.2.10` matches `example.test` and every
subdomain, respecting label boundaries: `notexample.test` does not match. When
several suffixes match, the longest one wins. `host-record=` entries are exact
matches only.

## Why are some queries not cached?

Queries that carry EDNS options (for example cookies or client subnet) can have
client-specific answers, so they bypass the shared cache. Plain queries are
cached with positive TTLs or SOA-backed negative TTLs, and served with
decremented TTLs.

## How do I validate a dnsmasq-style configuration?

```bash
cargo run -- check --config /path/to/dnsmasq.conf
cargo run -- check --config /path/to/dnsmasq.conf --strict
```

`--strict` turns unsupported-directive warnings into errors, which is
recommended in CI or before production changes.

## Where do I report bugs or security issues?

Bugs go through the repository issue forms. Security issues must follow
[SECURITY.md](../SECURITY.md) and must not be reported in public issues.