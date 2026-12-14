# Security Policy

**English** · [Português (Brasil)](SECURITY.pt-BR.md) · [Español (Latinoamérica)](SECURITY.es-419.md)

## Reporting a Vulnerability

If you discover a security vulnerability, please do not open a public issue.

Instead, report it privately through GitHub's
[private vulnerability reporting](https://github.com/nielsencampos/lotofacil/security/advisories/new).

Please include:
- A clear description of the issue
- Steps to reproduce
- Potential impact
- Suggested fix, if available

## Supported Versions

At this time, only the latest version of the project is supported with security updates.

## Scope

The project runs on one machine: PostgreSQL is published on `127.0.0.1` only, and the MCP
server talks over stdio and connects as `lotofacil_reader`, a role that can only read gold and
silver. The passwords in `.env.example` are for that local use; change them in `.env` if the
database is reachable by anyone else. A way around the reader role's limits (writing, reading
other schemas, escaping its timeout) counts as a vulnerability.
