# Mocks y tours

Mockear en lugar donde se resuelve la dependencia (módulo consumidor), no requests
entero sin necesidad. Mantener constraints/ACL reales para probar seguridad;
simular efectos externos, timeouts y repetición. No assertRaises(Exception) genérico.

Tours y helpers JS cambian: usar registro/imports de la rama real, no
web_tour.tour universal en 17+. Hoot se introduce en 18; comprobar activos del addon
y runner. No copiar edition/isActive/run sin fuente. Esperar condiciones con límite;
no sleeps arbitrarios ni polling de worker externo dentro de transacción de test.
