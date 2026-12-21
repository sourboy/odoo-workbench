# Mixin propio

AbstractModel con _name propio y descripción, campos/métodos que tienen un contrato
reutilizable. No _register=False para "ocultarlo de UI": impide registrarlo y puede
romper herencia. Para extender modelo existente con mixin declarar correctamente
_inherit y dependencias; no crear un modelo core nuevo. Probar composición y super.
Evitar abstracciones sin al menos una necesidad concreta de reutilización.
