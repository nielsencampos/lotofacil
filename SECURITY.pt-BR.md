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

O projeto roda numa máquina só: o PostgreSQL é publicado só em `127.0.0.1`, e o servidor MCP
conversa por stdio e se conecta como `lotofacil_reader`, um papel que só lê a gold e a silver.
As senhas do `.env.example` servem para esse uso local; troque-as no `.env` se mais alguém
conseguir acessar o banco. Um jeito de contornar os limites do papel de leitura (escrever, ler
outros schemas, escapar do limite de tempo) conta como vulnerabilidade.
