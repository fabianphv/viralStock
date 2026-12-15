# ViralStock 2.0

## Experiencia y datos

El diseño usa una paleta azul oscuro, esmeralda y blanco, tipografía del sistema y SVG originales. Las ilustraciones identifican categorías y no representan un SKU, marca ni producto fotografiado. Se sirven en local con tamaños declarados y carga diferida en tarjetas. La navegación inferior está reservada para pantallas pequeñas. Los estados de espera usan un aviso accesible y un esqueleto visual, con animaciones bajo la preferencia de movimiento del dispositivo.

El inicio ofrece sugerencias de búsqueda tomadas de referencias disponibles, ubicación y saludo desde la cuenta, históricos consultables, alertas y favoritos propios. Las categorías enlazan a Ahorro o al Radar aunque falten señales para un filtro. Las tarjetas distinguen referencias ODEPA, datos históricos de Bacán, interés de búsqueda y demanda pública.

Las tarjetas del Radar trazan hasta ocho observaciones verificadas y el indicador de crecimiento conserva las reglas existentes de semanas consecutivas y vigencia. El volumen de RSS corresponde a búsquedas y se mantiene separado de las series comparables. ViralScore muestra un anillo con la puntuación, factores y procedencia exclusivamente cuando la evaluación existente admite calcularlo.

El comparador privado en Ahorro recibe dos importes y sus cantidades, valida comuna y unidad comunes y exige que el usuario confirme la equivalencia del producto. El resultado expresa CLP por kilo, litro o unidad. Se calcula por POST, con autenticación y CSRF, queda fuera de la caché y no guarda los importes. Las listas guardadas y los escenarios de Negocios siguen disponibles con su comportamiento anterior.

## Fuentes y planes

- Los cotizadores de SERNAC se mantienen como consultas externas. La publicación de catálogos, promociones o precios de consumo de Líder, Jumbo, Santa Isabel, Unimarc, Tottus, aCuenta, Alvi y Mayorista 10 no acredita permiso para importar y republicar sus precios o fotografías. Se requiere un archivo o API autorizado con alcance de comuna, sucursal, fecha y condiciones de oferta. Las referencias históricas de Bacán permanecen separadas. [SERNAC](https://www.sernac.cl/portal/619/w3-propertyvalue-66629.html) · [Líder](https://www.lider.cl/landing/static/servicio-al-cliente/ya-compraste.html) · [Jumbo](https://www.jumbo.cl/informaciones-legales/terminos-y-condiciones) · [Tottus](https://www.tottus.cl/tottus-cl/content/terminos-y-condiciones).
- La API gratuita de ChileCompra puede informar licitaciones activas. El titular debe aceptar sus términos, iniciar sesión con ClaveÚnica y solicitar un ticket. Se conserva la carga automatizada de archivos masivos para demanda observada. La sección de avisos vigentes solo expone aquellos con estado, vigencia y frescura verificables, y remite a Mercado Público cuando el archivo no ofrece avisos aptos. [API oficial ChileCompra](https://www.chilecompra.cl/api/).
- El catálogo general mantiene 16 regiones y 346 comunas. Rancagua tiene cobertura de demanda pública según la unidad compradora. Los conjuntos de precios minoristas y mayoristas de ODEPA revisados carecen de observaciones de O’Higgins. [Cobertura territorial](cobertura-territorial.md).
- Precios de prueba mensuales en CLP: gratuito $0, Ahorro $990, Negocios $2.990 y completo $3.490. Los beneficios ampliados continúan bajo permisos del servidor y dependen de los datos disponibles. El propietario mantiene las activaciones internas con vencimiento. Los cobros siguen deshabilitados.

## Operación y publicación

Los gráficos compactos de la página Radar cargan los historiales acotados en una consulta adicional por página. La caché PWA cambió de versión para refrescar su shell público. Conserva su lista de rutas y archivos públicos. Las vistas privadas quedan fuera. Las fuentes automáticas, ventanas de actualización y copias rotativas anteriores siguen vigentes.

La opción SQLite con WAL en almacenamiento local también adquiere la reserva de escritura al comenzar transacciones explícitas. Esto reduce los conflictos al pasar de lectura a escritura dentro de una transacción. La base principal conserva su ajuste actual. Para producción quedan la carga sostenida con escrituras e importaciones, SMTP con recuperación real, copias en un medio independiente, revisión de privacidad, proxy HTTPS, monitorización y persistencia.

Render gratuito carece de disco persistente y su PostgreSQL vence tras 30 días. PythonAnywhere gratuito limita disco y ejecución y las cuentas nuevas carecen de tareas programadas gratuitas. Workers/D1 requiere adaptar Django y separar los ZIP masivos del entorno de ejecución. El piloto autogestionado sigue condicionado a conectividad confiable y pruebas de carga. Cloudflare Quick Tunnel se reserva para demostraciones temporales autorizadas. [Render](https://render.com/docs/free) · [PythonAnywhere](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/) · [Cloudflare D1](https://developers.cloudflare.com/d1/platform/limits/) · [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

La [guía de demostración](demostracion-temporal.md) describe la prueba local, el aislamiento y el procedimiento para móviles cuando se autorice volver a exponer la demo. Esta renovación permanece en local.

## Comprobaciones

Se verificó la restauración aislada de un respaldo previo, incluida la integridad SQLite, claves foráneas y el conteo de precios minoristas. Pasaron 52 pruebas automatizadas. Chrome recorrió Inicio, Ahorro, Radar, Negocios, Demanda pública e Inicio de sesión a 360, 768 y 1.366 píxeles. Se revisaron capturas de inicio en claro y oscuro, la barra inferior, la carga de ilustraciones y el ancho de la página.

Una base temporal en WAL completó 80 transacciones de lectura y escritura desde cuatro hilos sin pérdida de actualizaciones. También pasó la verificación local de la demo en Waitress, incluidas las cuentas de prueba, CSRF y las rutas PWA. Queda pendiente medir escrituras bajo carga sostenida junto a una importación real y verificar la instalación en teléfonos físicos.

En el recorrido local inicial, las vistas ya calentadas tardaron aproximadamente 140–490 ms. La primera carga del inicio móvil con recursos fríos tardó unos 2,2 s. Estas mediciones incluyen navegación local de Chrome y no representan latencia por internet.
