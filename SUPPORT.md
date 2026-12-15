# Support

## Supported versions

`masq-rs` is currently in **early alpha**. Fixes and security updates are applied to the `main` branch. No long-term support branches exist yet.

## Getting help

Before opening an issue:

1. Read the [README](README.md) and [Configuration Reference](docs/configuration.md).
2. Run `masqd check --config <file>` to validate the configuration.
3. Search existing [issues](https://github.com/zuoanCo/masq-rs/issues) for the same problem.
4. Review the [compatibility table](README.md#compatibility) to confirm the feature is implemented.

Use the issue templates for reproducible bugs, feature requests, and dnsmasq compatibility reports. Include:

- `masqd --version` and commit/OS details;
- the smallest configuration that reproduces the issue;
- the query or command used;
- expected and observed behavior;
- relevant logs with secrets and private data removed.

## Security

Do **not** report vulnerabilities in public issues. Follow [SECURITY.md](SECURITY.md).

## Response expectations

This is a volunteer-maintained project. Issues and pull requests are reviewed on a best-effort basis. Security reports are prioritized.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Engineering Standards](docs/engineering-standards.md).
