# Otros mixins

utm.mixin depende de utm; rating.mixin de rating; resource.mixin de resource;
mail.alias.mixin de mail. Leer campos y métodos de la rama instalada antes de usar:
no generar declaraciones que pretendan reproducirlos.

sequence.mixin no equivale a un Integer sequence para ordenar. No redefinir
account.move ni numeración fiscal con un ejemplo genérico; conservar workflow y
constraints de contabilidad. Para secuencia de un modelo nuevo evaluar ir.sequence
con configuración por compañía y pruebas concurrentes según requisitos del negocio.
