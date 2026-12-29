# Security policy

## Supported versions

Report issues against the latest revision of `main`. This portfolio case study
uses synthetic data. There is no production support commitment or backport
schedule for older copies.

## Reporting a vulnerability

Use **Report a vulnerability** on the [repository security page](https://github.com/phatcobra/spend-ops-control-tower/security)
when that option is available. If it is unavailable, open a public issue asking
the maintainer to enable a private reporting channel. Keep the description
generic until a private channel is available.

In a private report include the affected commit, component, expected behavior,
observed impact and a minimal example using fictional transactions. Omit
tokens, customer data, personal details, cloud account identifiers and private
logs. Do not test a deployed service without explicit permission. If credentials
were exposed, alert the owner privately so they can revoke or rotate them.

## Scope

An approval bypass, exposure of private data or untrusted input reaching a
privileged workflow warrants private review. An incorrect category on a
synthetic example can usually be discussed in a regular issue. Follow the
[contribution guide](CONTRIBUTING.md) to reproduce it offline.

The local replay needs no cloud credentials. Leave `TABLE_NAME` unset during
local checks. Keep optional AWS configuration in the designated GitHub
environment described in the [deployment guide](docs/DEPLOY.md).
