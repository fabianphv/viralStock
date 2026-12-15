# Validación comercial de ViralStock 2.0

## Caso Rancagua con $100.000

La prueba se hizo con el CUT 06101 y los datos cargados. El plan gratuito mostró 6.536 líneas con recepción conforme en Rancagua en los archivos de órdenes de octubre y noviembre de 2026. Toda O’Higgins registró 21.477 líneas en los mismos archivos. La geografía corresponde a la unidad compradora y el mes corresponde al archivo de envío. Una línea puede incluir varias unidades o servicios y no representa un cliente ni una orden individual.

En Rancagua aparecen servicios de catering (119 líneas en dos meses), sondas quirúrgicas (78) y reparación y pintura de carrocerías (43). Entre los rubros informados aparecen equipamiento y suministros médicos (1.084), equipamiento para laboratorios (346) y equipos y suministros de oficina (339). Las tarjetas priorizan los códigos ONU presentes en más meses y usan el número de líneas para desempatar. Muestran variación solo entre los dos archivos consecutivos más recientes cuando hay observaciones comparables para el producto en ambos. Estas cifras orientan qué consultar y cotizar. No establecen precios de venta, consumidores potenciales, entregas en la comuna ni licitaciones abiertas.

Con $100.000, el motor devolvió cero escenarios de ODEPA en Rancagua. No hay pares mayoristas y minoristas compatibles para esa ubicación. Tampoco hubo escenarios de cotizaciones privadas en una cuenta sin cotizaciones. El usuario puede ingresar una cotización vigente con adquisición, venta, unidades, transporte, impuestos y costos, y probar si el capital requerido queda dentro de su presupuesto. La aplicación mantiene separados el interés de búsqueda nacional, las compras públicas observadas y los escenarios de rentabilidad.

## Propuesta de suscripción

La experiencia gratuita permite ver tendencias públicas, un primer conjunto de escenarios y dos archivos mensuales de demanda. Negocios Premium conserva el límite de 24 escenarios en vez de cinco y hasta 36 meses en la vista de demanda pública, sujeto a los archivos disponibles. Las tarjetas de descubrimiento consultan hasta 12 meses disponibles en Premium. El precio de prueba es $2.990 CLP al mes.

Para un cliente de Rancagua, esos límites por sí solos todavía tienen un valor incierto. Si solo hay dos meses de datos por comuna o faltan precios compatibles, las funciones ampliadas aportan poco hasta que el cliente incorpore cotizaciones o crezca el historial. Antes de cobrar conviene comprobar en una demo si usuarios reales vuelven a comparar cotizaciones, si aprovechan el historial ampliado y qué categorías ofrecen cobertura suficiente. No se promocionan precios vigentes por sucursal ni se habilitan cobros.

## Operación y pruebas

La vista usa agregados existentes de los archivos oficiales de ChileCompra y una caché pública acotada a cinco minutos. No depende de fuentes adicionales. El presupuesto viaja por POST con CSRF. Los escenarios personales se consultan únicamente dentro de la cuenta y las respuestas quedan fuera de cachés compartidas. La comuna restringe tanto la consulta institucional como los escenarios elegibles. La URL pública de la demo sigue desactivada hasta autorización.

En la prueba local con la base existente, la evaluación de Rancagua demoró 167 ms con caché fría y 66 ms de mediana con caché caliente. Son mediciones secuenciales de Django local. La operación comercial sigue pendiente de pruebas sostenidas con usuarios y escrituras, infraestructura persistente y HTTPS, recuperación por correo y pruebas físicas en Android e iOS. Para los detalles de inicio aislado consulta la [guía de demostración](demostracion-temporal.md).
## Avisos, precios y alojamiento

Revisión del 13 de diciembre de 2026.

### ChileCompra

Las [condiciones de la API](https://www.chilecompra.cl/api/) contemplan integraciones de terceros y requieren atribuir los datos publicados. ViralStock muestra la dirección responsable, conserva únicamente metadatos del proceso y remite a la ficha oficial para postular. El [diccionario v1 de licitaciones](https://www.chilecompra.cl/wp-content/uploads/2026/03/Documentacion-API-Mercado-Publico-Licitaciones.pdf) documenta las fechas y la unidad compradora. La [guía oficial v2 de Compra Ágil](https://www.chilecompra.cl/wp-content/uploads/2026/05/Documentacion_API_Compra_Agil-2-1.pdf) documenta la autenticación por cabecera, los estados, la paginación y la cobertura regional del comprador. El v1 usa el ticket en la consulta HTTPS y el v2 en cabecera. La aplicación no transfiere el ticket al navegador ni lo guarda en la base. La obtención del ticket es gratuita y requiere ClaveÚnica y el formulario oficial.

El comando consulta el listado activo nacional y hasta 40 detalles v1, con una pausa entre fichas y prioridad parcial para compradores conocidos de Rancagua y O’Higgins. Compra Ágil consulta hasta dos páginas nacionales y seis dedicadas a O’Higgins, de 50 avisos por página, con deduplicación por código. La tarea tiene una ejecución horaria y cada conector evita repetir intentos dentro de 30 minutos. El máximo normal es de 49 solicitudes por ejecución. Las fechas se validan en zona chilena cuando la fuente no trae desfase, incluido el formato observado con un espacio entre fecha y hora. Los avisos dejan de mostrarse después de la fecha de cierre o tras seis horas sin verificación. La desaparición en un listado completo revoca su elegibilidad para mostrarse. La muestra de licitaciones de detalle y la paginación acotada de Compra Ágil entregan cobertura parcial. La ficha oficial prevalece. Errores y recuentos se registran en el panel privado de fuentes.

La comuna corresponde a la unidad compradora cuando v1 la identifica. Compra Ágil se muestra en un bloque regional separado, incluso al buscar por comuna. La ficha oficial permite confirmar lugar de entrega, requisitos, documentos y plazos. El primer llamado es para empresas de menor tamaño habilitadas y el segundo puede abrirse al resto de proveedores habilitados. El monto del comprador nunca filtra el capital de la persona usuaria. [Reglas de participación de Compra Ágil](https://www.chilecompra.cl/compraagil/).

### Precios y proveedores para O’Higgins

| Fuente comprobada | Utilidad operativa y límite |
| --- | --- |
| [Boletín mayorista diario ODEPA](https://www.odepa.gob.cl/publicaciones/boletines/boletin-diario-de-precios-y-volumenes-de-frutas-en-mercados-mayoristas) | Precios observados en días hábiles. El filtro nuevo muestra productos de origen O’Higgins en los mercados efectivamente monitoreados. O’Higgins no figura como región de mercado en la [cobertura publicada](https://www.odepa.gob.cl/precios/mayoristas-frutas-y-hortalizas). |
| [Catálogo abierto de Convenios Marco](https://datos-abiertos.chilecompra.cl/descargas/convenio-marco) | ChileCompra anuncia CSV de productos con precios para abastecimiento institucional. Las [planillas temáticas oficiales](https://www.chilecompra.cl/informacion-de-compras-publicas-ante-emergencias/) tienen su propia fecha de publicación. Se pueden consultar como referencia para vender al Estado. Las condiciones, especificaciones y entrega deben confirmarse. Estos precios no se importan como costo accesible al revendedor. |
| [Super10](https://www.super10.cl/locales) y [Cugat](https://cugat.cl/) | Super10 publica dos locales en Rancagua y ofertas con condiciones como Club 10. Cugat publica catálogos por campaña. No se verificó un canal estructurado ni permiso para sincronizar y republicar sus precios comercialmente. Enlaces directos y cotización confirmada por el usuario son la alternativa operativa. |
| [Cotizador SERNAC de Fiestas Patrias 2026](https://www.sernac.cl/app/cotizador-precios/cotizador-18) | Fuente oficial que filtra por comuna y declara su última carga el 14 de septiembre de 2026. Es una campaña temporal y no se confirmó exportación programable con permiso de reutilización comercial. |
| [Comisión Nacional de Energía](https://www.cne.cl/precios-en-linea/) | Consulta pública de combustible por estación y comuna, enlazada desde escenarios para estimar transporte. La [API de combustibles](https://api.tramites.cne.cl/) es un canal separado. ViralStock no incorpora credenciales adicionales ni replica el servicio. |

El RSS de Google Trends ahora reconoce más nombres de productos específicos y enlaza coincidencias recientes con la búsqueda del escenario. Solo se muestra interés de búsqueda a nivel nacional. La coincidencia es textual y no implica que el artículo tenga demanda comprobada, proveedor, stock ni margen.

### Infraestructura

[alwaysdata](https://help.alwaysdata.com/en/docs/admin-billing/billing/public-cloud-prices/) no permite uso lucrativo en su plan gratuito. [Koyeb](https://www.koyeb.com/docs/reference/instances) excluye volúmenes persistentes en la instancia gratuita. Su [PostgreSQL gratuito](https://www.koyeb.com/docs/faqs/pricing) ofrece 1 GB con cinco horas activas al mes. [Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) ofrece HTTPS temporal y URL variable para pruebas. Ninguna de estas opciones cumple todos los requisitos comerciales. Una instalación propia en equipo existente conserva SQLite y tareas, pero necesita un equipo disponible, respaldo separado, conectividad y HTTPS estable; queda sujeta a costos de operación y disponibilidad. El piloto existente sigue aislado hasta autorización de una prueba externa.

### Validación con datos reales

La primera sincronización autenticada del 13 de diciembre verificó 340 avisos vigentes de Compra Ágil, 242 con región compradora O’Higgins. Se comprobaron ocho tarjetas regionales con enlaces oficiales en cada vista, incluida la búsqueda de Rancagua. La API v1 permitió guardar ocho licitaciones vigentes en otras regiones antes de responder HTTP 429. La limitación reapareció en el reintento acotado y quedó registrada. El Programador de tareas confirmó un intervalo de una hora y una ejecución de control satisfactoria dentro de la ventana de protección de cuotas. La tarea lee el ticket cifrado con DPAPI en la sesión del propietario.

La migración es aditiva. Se verificó una copia SQLite previa y se reconfirmaron 310.489 precios minoristas ODEPA, 15.758 referencias mayoristas, 76.581 precios históricos Bacán, 53 observaciones Google Trends, 515.936 agregados ChileCompra y la cuenta ya existente. Con Rancagua y $100.000 se obtuvieron 6.536 líneas históricas de recepción conforme en la ventana disponible y cero escenarios compatibles de ODEPA. La consulta sirvió en 507 ms y nueve consultas SQL en una medición local con base real. El filtro de origen mayorista sirvió en 102 ms y cinco consultas SQL. Las cifras son una muestra, no una prueba de carga. Esta medición se realizó antes de configurar el ticket. Las pruebas con respuestas controladas no generan registros comerciales reales.

