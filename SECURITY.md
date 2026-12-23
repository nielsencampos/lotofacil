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

The project runs on one machine and opens no port: the database is a file, and the MCP server
talks over stdio. The server opens that file read-only, with no access to other files or the
network, and `query_sql` runs each query in a process of its own, with limits of time and memory.
A way around any of this (writing, reading other files, reaching the network, escaping the timeout
or, on Linux, the memory limit) counts as a vulnerability. On macOS and Windows the weaker memory
limit is [known](README.md#mcp-server). The project has no passwords: `.env` holds only settings.
