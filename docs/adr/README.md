# Architecture Decision Records

Architecture Decision Records (ADRs) capture decisions that affect safety boundaries, compatibility semantics, storage, protocols, or long-term maintenance.

## When to write an ADR

Write an ADR before merging a change that:

- adds `unsafe`, FFI, a custom parser, or a new cryptographic primitive;
- changes dnsmasq compatibility semantics or configuration behavior;
- changes cache, persistence, lease, or process architecture;
- introduces a new transport, storage engine, or external service;
- changes supported platforms or release/distribution policy.

## Process

1. Copy [`0000-template.md`](0000-template.md) to `NNNN-short-title.md`.
2. Fill in context, decision, alternatives, and consequences.
3. Open a pull request for discussion.
4. Update the ADR status to `Accepted` when merged, or `Superseded` when replaced.

ADRs are append-only history. Do not rewrite an accepted decision; supersede it with a new ADR.
