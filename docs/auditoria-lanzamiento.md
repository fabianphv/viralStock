# Auditoría de lanzamiento de ViralStock

Fecha de auditoría en Chile: 13 de diciembre de 2026. Alcance local, con datos existentes y restauraciones aisladas.

## Hallazgos y cambios

| Hallazgo | Corrección y límite |
| --- | --- |
| Inicio de sesión y recuperación admitían intentos reiterados | Se limita por IP la autenticación normal y de administrador en un contador compartido entre ambas rutas. Registro y recuperación tienen sus propios límites. Se devuelve HTTP 429. La aplicación ignora cabeceras de IP suministradas por el cliente. La memoria del limitador dura lo que dura el proceso. Un despliegue multiproceso requiere un limitador confiable compartido. |
| Tokens de recuperación y presupuesto en URL podían pasar al registro HTTP de desarrollo | Se redactan esos segmentos y el retorno OAuth. El proxy de producción debe redactar sus propios registros o excluir estas rutas de su registro de acceso. |
| Algunas respuestas de cuenta podían depender de una caché ajena a Django | Las rutas de cuenta, administración, cotizaciones y las respuestas autenticadas envían `private, no-store`. El Service Worker conserva solo recursos y un resumen público autorizado. |
| Comparación histórica de cadenas entre días distintos | Las diferencias ahora exigen el mismo código publicado y día de captura, además de la presentación compatible. Las demás capturas siguen consultables. |
| Riesgo de interpretar un comparador sin datos y un ranking antiguo como beneficios disponibles | Ahorro prioriza las fuentes disponibles. El Radar deja de ofrecer un ranking de RSS cuando la última captura supera 24 horas. El cambio de región espera una acción explícita de búsqueda. |
| Costos SQL de facetas y búsquedas históricas repetidas | Se unificó la consulta de facetas de ODEPA y se cachearon por tiempo limitado las zonas mayoristas y las páginas públicas de Bacán. La consulta de autorizaciones se realiza antes de consultar la caché de Bacán. |
| Bloqueos de SQLite mientras se reemplazaban agregados | Se preparó WAL opcional para un disco local y se sometió una restauración a tráfico durante una reimportación oficial. El archivo original conserva su configuración. |
| Copias nuevas de Windows podían guardarse debajo de un proyecto sincronizado | El respaldo rotativo usa por defecto `%LOCALAPPDATA%\ViralStock\Respaldos` en Windows. Se puede fijar `VIRALSTOCK_BACKUP_DIR` a un directorio privado. Las copias anteriores se conservaron y deben revisarse si quedaron sincronizadas. |

Revisé uso del ORM, consultas SQLite parametrizadas, validación de URL y formularios, autoescape de plantillas, DOM del gráfico, cookies y sesiones. Las pruebas incluyen cuentas, cambio y recuperación de clave, compras y favoritos de terceros, CSRF, datos de cotizaciones, buscadores con puntuación y HTML como texto, fuentes, escenarios y permisos. Ningún campo de formulario, parámetro URL o cambio de JavaScript concede los límites Premium, que el servidor calcula a partir del plan asignado a la cuenta y su vencimiento. Se auditó el conjunto fijado de dependencias con pip-audit. Este resultado cubre avisos conocidos en los paquetes auditados, de forma separada de Python, SQLite y Windows.

## Copia privada y recuperación

1. Crea una carpeta fuera de OneDrive cuyo acceso esté restringido a tu cuenta y al sistema. Ejecuta `python scripts/backup-project.py RUTA_PRIVADA`. El ZIP incluye código, documentación, dependencias declaradas y una instantánea SQLite coherente. Las credenciales del entorno, las tareas registradas en Windows y los originales de proveedores se conservan por separado cuando corresponda. Guarda las credenciales en tu gestor de secretos y protege la copia ZIP como información personal.
2. Extrae el ZIP en otra ubicación privada. Crea un entorno nuevo con `python -m venv .venv` e instala con `python -m pip install -r requirements-production.txt` usando el Python del entorno. La restauración de la auditoría se instaló sin red a partir de ruedas obtenidas previamente.
3. Verifica `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, conteos y `manage.py migrate --check`. Ejecuta `manage.py test`, `manage.py collectstatic --noinput` y comprueba los accesos locales. El guion `scripts/audit-load.py` requiere una restauración con marcador `.isolated-audit-db`, se enlaza solo a loopback y permite reproducir una importación de órdenes desde un ZIP oficial descargado.
4. Para volver a producción, detén web y tareas, conserva el estado actual, restaura en un directorio nuevo y reconfigura el secreto, DNS, HTTPS y SMTP. Restaura tareas desde los scripts cuando corresponda. Prueba la aplicación y el programador antes de retirar la copia anterior. Guarda otra copia privada en un medio independiente para recuperación ante pérdida del equipo.

## Verificación funcional, visual y de capacidad

Chrome comprobó siete pantallas a 360, 768 y 1366 píxeles, sin desbordamiento horizontal del documento. Se verificaron el enlace para saltar al contenido y el control interactivo del gráfico. También se comprobó el control por el Service Worker. La prueba de desconexión previa validó el resumen público y el bloqueo de la ruta de alertas. Quedan las pruebas en dispositivos iOS y Android físicos y con lector de pantalla.

Se verificaron las tres tareas de Windows y su último resultado correcto. La prueba de carga usó Waitress con 8 hilos, loopback, una base restaurada y siete rutas públicas, con dos lecturas por cliente simulado y caché previamente calentada. El CPU se expresa en segundos consumidos por el servidor durante la muestra y puede incluir más de un núcleo.

| Usuarios simultáneos | Solicitudes | Errores | Mediana | Percentil 95 | CPU servidor | RSS pico |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 20 | 0 | 255 ms | 361 ms | 0,88 s | 69,1 MiB |
| 50 | 100 | 0 | 2.469 ms | 3.039 ms | 6,17 s | 71,5 MiB |
| 100 | 200 | 0 | 3.007 ms | 3.357 ms | 8,72 s | 72,8 MiB |
| 50 durante la reimportación | 2.600 | 0 | 1.252 ms | 3.951 ms | 115,42 s en 118,90 s | 75,3 MiB |

La primera prueba durante la reimportación de 476.979 líneas registró bloqueos de SQLite y 54 tiempos de espera en 2.000 solicitudes. Luego se optimizaron consultas y se probó WAL en un disco local aislado. La repetición completó el mismo importador y la tabla muestra los resultados sin errores. Para el piloto se propone un límite inicial prudente de **10 clientes activos en simultáneo** y programar las importaciones fuera de la ventana del piloto. A 50 y 100 se completaron las lecturas, con espera perceptible. El equipo tenía ocho procesadores lógicos y 1,39 GiB de memoria disponible al decidir omitir la ráfaga de 500. La prueba no certifica carga sostenida, latencia de Internet, autenticaciones masivas ni concurrencia de múltiples escrituras.

## Modelo comercial propuesto

| Plan | Propuesta con funciones operativas | Condición para cobrar |
| --- | --- | --- |
| Gratuito · $0 | Mantener buscador ODEPA, histórico público, comparaciones básicas, favoritos, listas, alertas esenciales, Radar público y calculadoras manuales. | Base para medir ahorro y recurrencia. |
| Ahorro Premium · $990 | Ofrecer las comparaciones mayoristas ampliadas como beneficio de prueba. Mantener las referencias y las listas básicas accesibles en gratuito. | Validar si las zonas y productos cubiertos mejoran compras frecuentes. La disponibilidad actual de ofertas locales no sostiene un cobro. |
| Negocios Premium · $2.990 | Priorizar escenarios ampliados, sensibilidad por costos y más meses de demanda pública. Es la propuesta con mayor utilidad para quien compra o vende inventario. | Medir decisiones repetidas y cobertura por categoría. El historial disponible aún queda por debajo del máximo del plan. |
| Premium completo · $3.490 | Combinar los dos límites ampliados en las pruebas internas. | Medir si los mismos clientes usan Ahorro y Negocios. |

Los precios son provisionales. La interfaz conserva las pruebas internas. Precios vigentes por sucursal, estacionalidad con dos años completos, avisos de licitaciones abiertas y señales de ventas al consumidor siguen condicionados a cobertura comprobada.

## Publicación a $0

El entorno Windows existente permite un **piloto limitado**, condicionado a una ruta pública autorizada, un servidor WSGI de producción y un proxy HTTPS con renovación automática. El equipo puede conservar SQLite en un directorio local, con WAL probado, y ejecutar tareas programadas. Hay que comprobar si el ISP permite publicar y si existe una IP pública alcanzable o un dominio autorizado. Let’s Encrypt admite certificados para IP pública de corta duración. Cloudflare Tunnel con nombre estable requiere un dominio. Quick Tunnels tienen hostname temporal, carecen de garantía y limitan a 200 solicitudes en curso. La transferencia, la latencia y la disponibilidad del equipo siguen condicionadas por el enlace doméstico, la energía y las copias externas. [Let’s Encrypt](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) · [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/get-started/) · [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

Los planes gratuitos administrados revisados conservan los límites descritos en la [evaluación de alojamiento](producto-y-publicacion.md). Render gratuito usa disco efímero y Postgres con caducidad. Una cuenta nueva de PythonAnywhere no incluye tareas programadas. Workers y D1 requieren separar la ingesta masiva y adaptar el almacenamiento. La opción autogestionada evita servicios nuevos al iniciar si ya existe conectividad adecuada. A escala pueden aparecer costos de IP o dominio, energía, tráfico, almacenamiento externo, correo y migración a una base con mayor capacidad de escritura.

### Puerta de salida del piloto

- Mantener `DEBUG` desactivado, configurar una clave persistente y `ALLOWED_HOSTS` exacto. Correr Waitress en loopback detrás de un proxy que sirva `collectstatic`, gestione HTTPS y configure la identidad del cliente exclusivamente a través de un proxy confiable. El proxy debe sobrescribir cabeceras de confianza y reenviar el esquema seguro según la guía de Waitress. Valida cookies, redirecciones, HSTS y límite de autenticación a través del proxy real. [Waitress y proxy inverso](https://docs.pylonsproject.org/projects/waitress/en/stable/reverse-proxy.html).
- Configurar SMTP con STARTTLS mediante `VIRALSTOCK_SMTP_HOST`, `VIRALSTOCK_SMTP_PORT`, `VIRALSTOCK_SMTP_USER`, `VIRALSTOCK_SMTP_PASSWORD` y `VIRALSTOCK_FROM_EMAIL`. Confirma entrega y recuperación desde Internet. Fija `VIRALSTOCK_HSTS_SECONDS` después de verificar HTTPS. El alcance de subdominios y preload requiere revisar el dominio completo.
- Definir aviso de privacidad, retención y borrado, atención de derechos de titulares, custodia de respaldos y procedimiento de incidentes antes de registrar clientes. Evaluar los proveedores y posibles transferencias de datos. La Ley 21.719 está vigente desde el 1 de diciembre de 2026. [Biblioteca del Congreso Nacional de Chile](https://www.bcn.cl/leychile/navegar?f=2026-12-01&i=1209272).
- Hacer una prueba sostenida con escrituras de cuentas, HTTPs real y monitorización. Mantener el piloto limitado conforme a la prueba de carga. Evitar ofrecer disponibilidad comercial mientras falten las condiciones anteriores.
