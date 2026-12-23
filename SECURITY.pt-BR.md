# Política de Segurança

[English](SECURITY.md) · **Português (Brasil)** · [Español (Latinoamérica)](SECURITY.es-419.md)

## Como relatar uma vulnerabilidade

Se você encontrar uma vulnerabilidade de segurança, por favor não abra uma issue pública.

Em vez disso, relate de forma privada pelo
[relato privado de vulnerabilidades](https://github.com/nielsencampos/lotofacil/security/advisories/new) do GitHub.

Inclua, por favor:
- Uma descrição clara do problema
- Os passos para reproduzir
- O impacto possível
- Uma sugestão de correção, se tiver

## Versões com suporte

No momento, só a versão mais recente do projeto recebe correções de segurança.

## Escopo

O projeto roda numa máquina só e não abre nenhuma porta: o banco é um arquivo, e o servidor MCP
conversa por stdio. O servidor abre esse arquivo só para leitura, sem acesso a outros arquivos nem
à rede, e a `query_sql` roda cada consulta num processo separado, com limites de tempo e de
memória. Um jeito de contornar qualquer parte disso (escrever, ler outros arquivos, chegar à rede,
escapar do limite de tempo ou, no Linux, do limite de memória) conta como vulnerabilidade. No macOS
e no Windows, o limite de memória mais fraco já é [conhecido](README.pt-BR.md#servidor-mcp). O
projeto não tem senhas: o `.env` só guarda configurações.
