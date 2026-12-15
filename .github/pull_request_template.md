## Summary

<!-- What changed, and why? Link related issues with "Closes #123" when applicable. -->

## Motivation

<!-- What problem does this solve? Include dnsmasq behavior or user impact when relevant. -->

## Compatibility and behavior

<!-- Describe user-visible changes. If this changes dnsmasq compatibility, cite the behavior or fixture. -->

- [ ] No user-visible behavior change
- [ ] Behavior/config documentation updated
- [ ] dnsmasq compatibility impact documented

## Verification

<!-- Paste the commands and key results. -->

```text
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features
python3 scripts/check_links.py
```

## Security and operations

<!-- Note parser, privilege, network, timeout, memory, logging, or deployment impact. Write "None" if not applicable. -->

## Checklist

- [ ] PR title follows Conventional Commits (`feat(scope): summary`, `fix(scope): summary`, etc.)
- [ ] Tests cover the new behavior or regression
- [ ] Documentation was updated where needed
- [ ] Project code contains no `unsafe`
- [ ] No secrets, private keys, or real customer network captures are included
- [ ] I ran the relevant local checks or explained why they could not run
