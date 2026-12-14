# Política de seguridad

[English](SECURITY.md) · [Português (Brasil)](SECURITY.pt-BR.md) · **Español (Latinoamérica)**

## Cómo reportar una vulnerabilidad

Si encuentras una vulnerabilidad de seguridad, por favor no abras un issue público.

En su lugar, repórtala de forma privada mediante el
[reporte privado de vulnerabilidades](https://github.com/nielsencampos/lotofacil/security/advisories/new) de GitHub.

Incluye, por favor:
- Una descripción clara del problema
- Los pasos para reproducirlo
- El impacto posible
- Una sugerencia de corrección, si la tienes

## Versiones con soporte

Por ahora, solo la versión más reciente del proyecto recibe actualizaciones de seguridad.

## Alcance

El proyecto corre en una sola máquina: PostgreSQL se publica solo en `127.0.0.1`, y el servidor
MCP se comunica por stdio y se conecta como `lotofacil_reader`, un rol que solo puede leer gold
y silver. Las contraseñas de `.env.example` son para ese uso local; cámbialas en `.env` si
alguien más puede acceder a la base de datos. Una forma de saltarse los límites del rol de
lectura (escribir, leer otros esquemas, escapar de su límite de tiempo) cuenta como
vulnerabilidad.
