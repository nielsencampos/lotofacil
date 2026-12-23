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

El proyecto corre en una sola máquina y no abre ningún puerto: la base de datos es un archivo, y el
servidor MCP se comunica por stdio. El servidor abre ese archivo en modo de solo lectura, sin acceso
a otros archivos ni a la red, y `query_sql` ejecuta cada consulta en un proceso aparte, con límites
de tiempo y de memoria. Una forma de saltarse cualquier parte de esto (escribir, leer otros
archivos, llegar a la red, escapar del límite de tiempo o, en Linux, del límite de memoria) cuenta
como vulnerabilidad. En macOS y Windows, el límite de memoria más débil ya es
[conocido](README.es-419.md#servidor-mcp). El proyecto no tiene contraseñas: `.env` solo guarda
configuración.
