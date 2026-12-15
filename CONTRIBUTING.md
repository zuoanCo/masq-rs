# Contributing to masq-rs

Thanks for helping build a memory-safe, dnsmasq-compatible daemon.

## Design principles

1. **Compatibility is a feature.** Prefer matching documented dnsmasq behavior and existing configuration syntax over inventing a new experience.
2. **Make gaps explicit.** Unsupported directives and unimplemented behavior should produce warnings or errors—not silent fallbacks.
3. **Keep the security boundary small.** Do not add `unsafe` without a strong reason and a focused review. Prefer well-reviewed protocol crates from the Rust ecosystem.
4. **Tests are part of the implementation.** Every behavior change should have a unit or integration test. Packet parsing and configuration parsing changes should also consider fuzzing.
5. **No real internet dependency in tests.** Use local mock upstreams and deterministic fixtures.

## Development workflow

```bash
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features
```

Before opening a PR:

- keep the change focused and explain the user-visible behavior;
- add or update tests;
- update `README.md` when supported configuration syntax or behavior changes;
- include a dnsmasq comparison or reference when claiming compatibility;
- avoid committing generated `target/` files or local configuration secrets.

## Good first areas

- Add tests for configuration parser edge cases.
- Add compatibility fixtures based on public dnsmasq behavior.
- Improve negative caching and SOA TTL edge cases.
- Add fuzz targets for configuration and DNS packet handling.
- Implement DHCPv4 packet parsing and lease allocation behind well-tested pure-Rust modules.

## Commit style

Short, imperative commit subjects are preferred, for example:

```text
feat(dns): support addn-hosts files
fix(cache): clamp negative TTLs to SOA minimum
test(config): reject malformed server ports
```

## Reporting bugs

Please include:

- `masqd --version`;
- the smallest configuration file that reproduces the issue;
- the exact query or client command;
- expected and observed behavior;
- whether real dnsmasq behaves differently for the same input.

Security issues must follow [SECURITY.md](SECURITY.md).

## Regenerating README media

The hero graphics, architecture diagram, product tour MP4, and demo GIFs are generated from source with:

```bash
pip install pillow numpy imageio-ffmpeg
python scripts/render_media.py
```

Outputs are written to `docs/assets/` and `docs/assets/video/`. Keep generated asset changes in the same pull request as any copy or layout changes that require them.
