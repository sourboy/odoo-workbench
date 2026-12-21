# mail.thread

Añadir depends mail y heredar mixin solo si chatter es necesario. No redefinir
message_ids/followers ni action_confirm del core para imitar tracking. El coste
depende de campos cambiados, mensajes, seguidores y notificaciones, no una fórmula
fija por registro. Limitar tracking según requisitos de auditoría; no borrarlo
como optimización automática. No existe receta universal _tracking_trackable=False.

Extender modelo existente conserva _inherit con su nombre. En modelo nuevo declarar
_name propio y _inherit=["mail.thread"]. Probar permisos, suscripción y efectos
externos; no desactivar notificaciones sin decisión funcional.
