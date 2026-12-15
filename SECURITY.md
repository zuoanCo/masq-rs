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

## Threat model notes

The daemon is intended to run on untrusted networks and process DNS packets from arbitrary clients and upstream servers. Areas that need especially careful review include:

- DNS message parsing and response construction;
- cache key correctness and cache-poisoning resistance;
- transaction IDs, source-port handling, and upstream response matching;
- configuration parsing, especially include files and path handling in future versions;
- privilege dropping, socket binding, and service hardening in future packaging;
- future DHCP lease state machines and network-facing option parsing.

Using Rust removes many memory-safety bug classes, but it does not eliminate logic bugs, denial-of-service risks, protocol confusion, configuration errors, or dependency supply-chain risk. Reports about any of those are welcome.
