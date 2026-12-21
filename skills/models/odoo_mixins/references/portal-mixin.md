# portal.mixin

Aporta access_url/access_token y helpers; no aporta automáticamente propietario
partner_id ni publica una ruta autorizada. No generar tokens con compute improvisado.
El controller debe comprobar documento/usuario/token con contrato real de serie.
Token puede dar acceso limitado: no filtrar ni registrarlo. No añadir ACL portal
amplia sin reglas. Probar IDs ajenos, token inválido/expiración si aplica, attachment
y enlaces. No existe orden universal mail.thread/portal.mixin que garantice seguridad.
