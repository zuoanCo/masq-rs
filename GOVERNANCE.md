# Governance

## Project stage

`masq-rs` is an early-stage open-source project maintained by [@zuoanCo](https://github.com/zuoanCo). The project is maintainer-led with an open contribution process: contributors are encouraged to propose issues, open pull requests, and participate in technical discussions.

## Decision making

- **Routine changes** are decided through issue discussion and pull request review.
- **Compatibility decisions** follow [ADR-0001](docs/adr/0001-compatibility-first.md) and must make user-visible behavior explicit.
- **Significant architectural, security, storage, or compatibility changes** require an ADR in [`docs/adr/`](docs/adr/README.md).
- **Breaking changes** require an issue, milestone assignment, and release-note entry before merge.
- If consensus is not reached, the maintainer makes the final decision and records the rationale in the issue or ADR.

## Maintainer responsibilities

Maintainers are expected to:

- review contributions for correctness, safety, and compatibility;
- keep CI, security scanning, and release automation healthy;
- document unsupported behavior and compatibility gaps honestly;
- respond to security reports through the private process in [SECURITY.md](SECURITY.md);
- follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Contribution path

Sustained contributors who demonstrate sound technical judgment, constructive review behavior, and respect for the project's security and compatibility standards may be invited to become maintainers. Maintainer access is granted by the current maintainer and recorded in [`.github/CODEOWNERS`](.github/CODEOWNERS).

## Releases

Release cadence is milestone-driven rather than date-driven. A release is published only after required CI and security checks pass. Release notes and binaries are produced by repository automation.

## Conflict resolution and conduct

Technical disagreements should focus on evidence: tests, traces, protocol specifications, and compatibility comparisons. Conduct concerns should be reported through the contact method in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Changes to governance

Governance changes are proposed by pull request and require maintainer approval.
