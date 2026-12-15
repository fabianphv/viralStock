# Primera demostración externa de ViralStock

Cloudflare Quick Tunnel puede enlazar un proceso local a una URL HTTPS temporal sin abrir puertos entrantes del router, registrar una tarjeta ni comprar dominio. El enlace cambia entre sesiones, carece de garantía de disponibilidad y el servicio limita a 200 solicitudes en curso. Tampoco permite SSE. El valor de 200 es un límite de Cloudflare. La demo admite seis peticiones dinámicas en curso y se recomienda invitar a un máximo de diez personas activas, con uso gradual. [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

## Arranque y cierre en Windows

Abre PowerShell en la raíz de ViralStock. Los ejecutables dedicados se buscan en `%LOCALAPPDATA%\ViralStock\DemoTools`. Usa un entorno con `requirements-production.txt` y un cloudflared aprobado. Puedes indicar rutas mediante `-PythonExe` y `-CloudflaredExe`. Los scripts no descargan ni instalan dependencias.

```powershell
# Comprobación local. No crea un túnel.
.\scripts\start-demo.ps1

# Ejecuta solo al autorizar que el enlace sea accesible desde Internet.
.\scripts\start-demo.ps1 -Publicar -Minutos 45

# En otra terminal PowerShell, dentro del proyecto.
.\scripts\stop-demo.ps1
```

Mantén abierta la terminal de inicio. La opción `-Publicar` abre un túnel saliente y muestra la URL solo si supera las comprobaciones locales. El enlace es accesible para quien lo conozca. Compártelo solo con las personas invitadas y facilita las credenciales de prueba por separado. La sesión dura 45 minutos por defecto y admite entre 5 y 120. Usa el script de detención o Ctrl+C para cerrar la sesión y esperar a que el programa confirme. El cierre normal termina cloudflared y retira la base desechable. 

Cada sesión genera contraseñas nuevas para `demo-gratuito` y `demo-negocios`. La segunda tiene Negocios Premium de prueba. Las contraseñas solo aparecen en la terminal de la sesión pública. Usa ambas cuentas en **Demanda pública** o **Escenarios con datos de mercado** para comprobar sus límites. La demo permite leer datos públicos y ejecutar las calculadoras con valores ficticios. El registro, la recuperación, los perfiles, las cotizaciones privadas y las mutaciones de alertas o favoritos quedan fuera.

## Aislamiento y seguridad

Si falla el inicio, consulta `%LOCALAPPDATA%\ViralStock\Demo\cloudflared-ultimo.log`. El lanzador distingue la solicitud de hostname del registro de la conexión y espera hasta 90 segundos. `-Protocolo auto` permite la selección de transporte de cloudflared. Si el registro indica un problema de QUIC, `-Protocolo http2` permite probar TCP 7844. La solicitud inicial de hostname usa HTTPS al API de Quick Tunnel y ocurre antes de seleccionar el transporte del conector.

Cada ejecución migra una SQLite vacía fuera de la carpeta del proyecto. Copia desde el original abierto en modo lectura solo mediante tablas públicas permitidas. Se incluyen referencias ODEPA, histórico Bacán autorizado, series de búsqueda Google Trends autorizadas, la última captura RSS pública y datos publicados de ChileCompra. Quedan fuera las cuentas reales, sesiones, credenciales, cotizaciones, perfiles, planes de producción, memorias de proveedores y respaldos. Se omiten detalles operativos del RSS y se reducen parámetros de los enlaces exportados. Los importadores periódicos permanecen ligados al proyecto principal.

Waitress se vincula a `127.0.0.1` en un puerto asignado por el sistema. Solo acepta el hostname exacto que devuelve el túnel. Confía en `X-Forwarded-Proto` únicamente desde loopback y descarta los demás encabezados de proxy que controla Waitress. Cloudflare sobrescribe el esquema con el protocolo del cliente. Django sigue con `DEBUG=False`, CSRF activo, cookies Secure, sesión HttpOnly y ningún host comodín. Los dos paneles administrativos están bloqueados antes de llegar a Django. Solo se sirven los recursos estáticos enumerados de la app. [Encabezados HTTP de Cloudflare](https://developers.cloudflare.com/fundamentals/reference/http-headers/) · [Proxy inverso de Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/reverse-proxy.html).

## Prueba desde otro dispositivo después de autorizar

1. Con la sesión pública iniciada, abre la URL HTTPS desde un equipo fuera de la red local o un celular con datos móviles. Comprueba que el navegador no advierta de un certificado inválido. Verifica que inicio, datos comerciales y el archivo manifest se carguen en el mismo dominio.
2. En Android, abre el menú de Chrome y usa **Instalar aplicación** o **Agregar a pantalla de inicio**. En iOS abre Safari y usa **Compartir → Agregar a inicio**. Abre desde el icono y verifica el modo independiente.
3. Carga el inicio con conexión. Activa el modo avión y abre de nuevo la app. Debe aparecer el resumen público guardado. Desactiva el modo avión y entra con `demo-negocios`. Comprueba el nombre del plan y un escenario de prueba. Cierra sesión y prueba `demo-gratuito`.
4. Abre `/admin/`, `/cuenta/fuentes/` y `/db.sqlite3`. Deben responder 404. Luego detén la demo y verifica que el enlace deja de servir ViralStock. Desinstala el icono temporal si el dispositivo lo conserva después del cierre.

La comprobación local prueba los componentes y las rutas de instalación, el rechazo de orígenes CSRF ajenos y las dos cuentas. En un dispositivo externo se debe confirmar el manejo real de TLS por Cloudflare y la instalación de la PWA con el enlace de esa sesión.

## Para una publicación comercial permanente

Se necesita un hostname estable, HTTPS con renovación, servidor y conexión con disponibilidad comprobada, almacenamiento persistente, recuperación fuera del equipo, correo de cuentas, política de privacidad y una prueba sostenida con escrituras y usuarios reales. El túnel temporal y su dirección cambiante sirven para validar la demo. No ofrecen garantías de continuidad. Consulta la [auditoría de lanzamiento](auditoria-lanzamiento.md).
## Comprobación previa a la demostración móvil

Desde PowerShell, `.scriptsstart-demo.ps1` ejecuta la validación local y elimina la sesión temporal cuando termina. La opción `-Publicar` se reserva para una autorización nueva. La preparación registra por separado los avisos de Compra Ágil y las licitaciones que cumplen la fecha de cierre y la ventana de verificación de seis horas. El recuento corresponde al momento de crear la copia y puede disminuir durante la sesión. La copia usa datos públicos y dos cuentas ficticias. El proceso de demostración limpia las variables de ViralStock heredadas antes de cargar Django y no consulta ChileCompra.

Para comprobar la separación territorial, abre **Negocios → Escenarios y compras públicas**, selecciona Rancagua y evalúa $100.000. El presupuesto corresponde a los escenarios de inversión. Una Compra Ágil regional aparece con la ubicación de su unidad compradora a nivel regional y remite a la ficha para consultar la comuna y el lugar de entrega.

El sincronizador de la instalación principal guarda la fecha de reintento que indica ChileCompra en HTTP 429. Si la cabecera falta o no es interpretable, espera una hora. Cada conector tiene su propia espera. En una ejecución posterior reanuda las consultas cuando se cumple el plazo. La demo usa la instantánea pública y oculta los avisos cuando caducan.

## Demostración en la misma WiFi

Desde PowerShell en la carpeta del proyecto, ejecuta `.scriptsstart-demo.ps1 -Wifi`. Abre en ambos dispositivos la dirección HTTP que imprime la terminal. Usa la IPv4 de la interfaz WiFi seleccionada y el puerto 8765 por defecto. El equipo servidor escucha exclusivamente en esa IPv4 y acepta conexiones desde su misma subred privada. Se mantiene la copia desechable, la validación CSRF, el límite de concurrencia y el bloqueo de paneles y archivos internos.

La sesión por WiFi usa HTTP y es anónima. Permite explorar los datos públicos y probar las calculadoras con valores ficticios. Inicio de sesión e instalación de la PWA requieren la demostración HTTPS. Deja abierta la terminal de inicio y termina la sesión con `.scriptsstop-demo.ps1` desde otra terminal. `.scriptsstart-demo.ps1 -Wifi -Verificar` realiza las comprobaciones y cierra la sesión automáticamente.

Si el computador abre la dirección y el celular no, comprueba que ambos estén en la misma WiFi y que el punto de acceso permita comunicación entre clientes. Si Windows bloquea la conexión, puedes iniciar PowerShell como administrador y ejecutar `.scriptsstart-demo.ps1 -Wifi -PermitirFirewall`. Esa opción permite únicamente al proceso de Python recibir TCP en la IP, interfaz, puerto y subred de la demo. La regla se retira al parar la sesión normalmente. No hace falta modificar el perfil de red, el firewall global ni el router.

