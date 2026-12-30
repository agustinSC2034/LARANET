# LARANET — instrucciones para agentes y colaboradores

## Publicación de la web pública

- La web de producción es https://laranet.com.ar/. La fuente de los archivos públicos gestionados es este repositorio, rama `main`.
- El flujo de GitHub Actions `LARANET - despliegue diario` verifica y publica en Ferozo a las 03:17 de Argentina (06:17 UTC). No depende de la computadora local ni de una sesión abierta del panel.
- La publicación se habilita con la variable de repositorio `LARANET_DEPLOY_ENABLED=true`. Para detenerla temporalmente, cambiarla a `false`. No cambiar esta configuración sin autorización del responsable.
- Los cambios fusionados a `main` podrán salir automáticamente a producción. Para trabajo sin permiso de publicación, mantenerlos en una rama y PR sin fusionar.
- Antes de integrar cambios, ejecutar `node tests/central-public.test.cjs` y revisar el diff, la web y las referencias afectadas. Si se solicita actualizar precios, confirmar los valores autorizados y verificar todas las páginas que los muestran.
- Flujo manual: `workflow_dispatch` en `main`; `verify` es solo lectura (modo predeterminado), `publish` es publicación inmediata cuando está habilitada. No afirmar que se publicó hasta ver el resultado satisfactorio del flujo y la web actualizada.
- La sincronización está limitada a `index.html` y archivos web permitidos en `alcances`, `assets`, `atencion`, `ayuda`, `datos-personales` y `js`. No publica `autogestion`, `.htaccess`, scripts de desarrollo, configuración privada ni archivos fuera de ese alcance. No elimina archivos remotos ajenos.
- Verificar el estado en https://github.com/agustinSC2034/LARANET/actions/workflows/deploy-laranet.yml. Una publicación exitosa comprueba HTTPS y registra el SHA servido en https://laranet.com.ar/laranet-deploy-version.txt.
- En caso de fallo, comprobar el registro sin buscar ni imprimir secretos. Revisar el intento de reversión y el estado del sitio. No repetir ni editar producción a ciegas; si se requiere acceso manual a Ferozo, solicitarlo al responsable.
- Las credenciales de FTPS viven solo en secretos del entorno de GitHub Actions; no leerlas, exportarlas, registrarlas ni incluirlas en este repositorio. No bajar la seguridad de TLS ni cambiar el alcance del despliegue sin una revisión y autorización específica.
