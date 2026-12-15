# Arquitectura inicial y fuentes de datos

Auditoría de datos y evaluación de fuentes del 12 de diciembre de 2026.

La revisión del 13 de diciembre incorpora [la operación con fuentes abiertas, cobertura y alojamiento](fuentes-abiertas-y-operacion.md), incluidos ODEPA mayorista y ChileCompra OCDS.

La etapa comercial amplía esta revisión en [Radar, ViralScore y validación comercial](radar-viralscore-y-validacion.md). La capa `commerce` incorpora cotizaciones privadas y modelos de procedencia distintos de las observaciones agregadas de ODEPA.

La carga verificada de Bacán y las conexiones preparadas se detallan en [Integraciones de datos comerciales](integraciones-comerciales.md). El archivo de Bacán tiene un modelo propio que carece de comuna, sucursal y fecha de vigencia. El comparador vigente conserva sus requisitos geográficos y de procedencia.

## Recurso ODEPA en operación

Se descargó el CSV oficial completo de 2026. La ficha indicaba última actualización el 11 de diciembre de 2026 y licencia **Creative Commons Attribution** (`cc-by`). La descarga pesó 56.479.362 bytes y su SHA-256 fue `256f7aabd39f5fe762f9de3d99564ee29d81e914a3323d5a0d93483f44134da4`. El catálogo CKAN se consultó también en vivo y devolvió el mismo recurso. [Ficha y diccionario oficial](https://datos.odepa.gob.cl/dataset/precios-consumidor/resource/9f885df4-afeb-4b75-8bab-9334f79db00f).

El CSV tiene 15 columnas, texto UTF-8, comas como delimitador, campos entre comillas, fechas ISO, mínimo y máximo enteros en CLP y promedio con coma decimal y seis decimales. Las 310.489 filas abarcan 50 semanas observadas, desde el 29 de diciembre de 2025 hasta el 11 de diciembre de 2026. Se encontraron 20 unidades, entre ellas CLP por kilo (215.411 filas), unidad (53.368), litro (1.638), envase de 1 kilo y bandeja de 12 unidades. El importador conserva la unidad original y el promedio publicado.

| Región observada | Filas |
| --- | ---: |
| Arica y Parinacota | 14.817 |
| Coquimbo | 26.712 |
| Valparaíso | 56.524 |
| Metropolitana | 65.771 |
| Maule | 25.156 |
| Ñuble | 23.097 |
| Biobío | 27.141 |
| La Araucanía | 52.850 |
| Los Lagos | 18.421 |
| O’Higgins, fuera de cobertura | 0 |

La revisión no encontró menciones a Rancagua en el campo sector. Las 154.298 filas de «Supermercado» y 5.234 de «Supermercado en Línea» son agregados semanales. Cada observación conserva su región, sector, tipo de comercio, producto y presentación.

La carga usa una transacción, conserva las observaciones existentes que no aparecen en la descarga y actualiza el período y sus precios cuando reaparece la misma clave. Descarta duplicados idénticos dentro del archivo y aborta ante filas inválidas o valores en conflicto para la misma clave. El Programador de tareas ejecuta el mismo comando mediante un disparador semanal y evita que se solapen ejecuciones de la misma tarea. La ejecución manual del 12 de diciembre de 2026 a las 22:41:42 devolvió código 0. La base conservó 310.489 filas y el filtro local de O’Higgins devolvió cero. Pasaron ocho pruebas automatizadas, incluida la consulta administrativa y el rechazo de cambios desde esa interfaz.

## Datos disponibles y límites

| Fuente | Acceso y permisos observados | Uso inicial en ViralStock |
| --- | --- | --- |
| ODEPA al consumidor | Gratuito, CC Attribution y actualización semanal. CSV oficial descubierto mediante CKAN. [Recurso oficial](https://datos.odepa.gob.cl/dataset/precios-consumidor/resource/9f885df4-afeb-4b75-8bab-9334f79db00f) · [Preguntas frecuentes](https://datos.odepa.gob.cl/pfrecuentes) | Única integración operativa. El esquema carece de cadena, sucursal, SKU y condiciones promocionales. |
| SERNAC | Cotizador público gratuito por campañas, con precios por establecimiento. El cotizador de Fiestas Patrias 2026 anuncia actualizaciones durante la campaña y remite a la tienda para verificar stock y precio. Sin canal comercial reutilizable ni frecuencia permanente confirmados. [Cotizador](https://www.sernac.cl/app/cotizador-precios/cotizador-18) · [Lanzamiento](https://www.sernac.cl/portal/604/w3-article-89167.html) | Consulta manual. Pendiente confirmar cobertura en Rancagua y disponibilidad de una descarga reutilizable mediante un canal oficial. |
| Líder, Jumbo, Santa Isabel, Unimarc y Tottus | Canales de compra consultables públicamente. Precios y promociones sujetos a campañas, canal y ubicación. La revisión no confirmó una API pública con autorización comercial, frecuencia comprometida ni precio de licenciamiento para estas cadenas. [Líder](https://www.lider.cl/v/ofertas) · [Jumbo](https://www.jumbo.cl/informaciones-legales) · [Santa Isabel](https://www.santaisabel.cl/informaciones-legales) · [Unimarc](https://centrodeayuda.unimarc.cl/hc/es-419/categories/6333810425879-Ofertas-y-promociones) · [Tottus](https://www.tottus.cl/tottus-cl/content/terminos-y-condiciones) | Para Rancagua, evaluar un acuerdo para un CSV o API con fecha, sucursal o zona de despacho, SKU, stock y condiciones de la oferta. |
| Bacán | Instantánea de precios en línea del 21 al 24 de noviembre de 2026, publicada por su autor con licencia CC BY 4.0. Incluye Líder, Jumbo, Santa Isabel y Unimarc, además de aCuenta, Alvi y Central Mayorista. Excluye Tottus. No publica una cadencia de entrega para esta instantánea. [Ficha y metodología](https://huggingface.co/datasets/bacan/chile-supermarket-prices-2026-11) | Candidato gratuito para estudiar equivalencias históricas. Antes de adoptar, confirmar permisos de origen, derechos sobre cada campo y cobertura local. Sin validación de sucursal en Rancagua. |
| Pricto | El proveedor declara capturas diarias. Plan gratuito con 100 créditos mensuales y 30 días de historial. Sus términos condicionan visualización y redistribución al plan. Publica un precio específico para redistribución. [Precios](https://pricto.dev/precios) · [Términos](https://pricto.dev/terminos) | El plan gratuito sirve para pruebas limitadas. Pendientes derechos de uso en ViralStock y cobertura por sucursal. Sin contratación. |
| Google Trends | Consulta gratuita para Chile, exportación y RSS oficiales. Google indica una actualización promedio cada 10 minutos para Trending Now y sujeta la reutilización a sus términos. La API histórica está en alfa con acceso por solicitud y cuotas por confirmar. [Chile](https://trends.google.com/trending?geo=CL&hl=es) · [Frecuencia](https://blog.google/products-and-platforms/products/search/google-trends-trending-now-update/) · [RSS y exportación](https://support.google.com/trends/answer/3076011?hl=es) · [Citación](https://support.google.com/trends/answer/4365538?hl=es) · [API alfa](https://developers.google.com/search/apis/trends) | Señal de búsquedas en auge para investigación. Puede incluir noticias o eventos ajenos al comercio. Pendiente validar términos para un flujo automatizado del producto. |
| Mercado Libre Trends | Recurso oficial con actualización semanal para Chile y acceso mediante token. Licencia limitada a los fines del programa. No se acreditaron cuota, costo efectivo o autorización para redistribución comercial en ViralStock. [Tendencias](https://developers.mercadolibre.cl/en_us/api-docs/trends) · [Términos para Chile](https://developers.mercadolibre.cl/es-cl-terminos-y-condiciones) | Candidato para señales de búsqueda del marketplace. Un ranking semanal no aporta volúmenes de ventas efectivos. |
| INE y Banco Central | Indicadores públicos de consulta gratuita. El ICEM y el IVOCM tienen periodicidad mensual. Confirmar términos de reutilización para publicar series transformadas. [INE](https://www.ine.gob.cl/estadisticas-por-tema/comercio-y-servicios/actividad-mensual-del-comercio) · [Banco Central](https://www.bcentral.cl/documents/d/banco-central/indice-de-ventas-online-del-comercio-minorista-ivocm-pdf?download=true) | Contexto agregado por categorías o actividades. La granularidad publicada no identifica productos emergentes por SKU. |
| TikTok Creative Center | Consulta pública gratuita con tendencias y anuncios. Pendientes permisos y frecuencia de una API para redistribución. Los términos comerciales restringen el uso de scripts automatizados con la tecnología comercial. [Creative Center](https://ads.tiktok.com/help/article/creative-center?lang=en) · [Términos](https://ads.tiktok.com/i18n/official/article?aid=10023147) | Investigación manual dentro de los términos. |
| ODEPA mayorista | CSV gratuito bajo CC Attribution. Publica observaciones de días hábiles de frutas y hortalizas, con mercado, origen, presentación y volumen. Su cobertura declarada excluye O’Higgins como ubicación de mercado. [Conjunto oficial](https://datos.odepa.gob.cl/es/dataset/precios-mayoristas-de-frutas-y-hortalizas) · [Recurso 2026](https://datos.odepa.gob.cl/dataset/33f10516-acbe-4446-b633-68244b9b6b26/resource/580beca0-e87e-4dd4-9e8a-0bd92773f4a6) | Buena referencia para comparar mercados, con un modelo propio para fecha, compra por volumen y presentación. Una observación de mercado no es una cotización vigente de un proveedor identificado. |
| ChileCompra | Descargas públicas gratuitas de órdenes, ofertas, OCDS y Convenio Marco. El portal describe actualización mensual para los datos procesados. Revisar condiciones del conjunto y limitar el tratamiento a los datos necesarios. [Descargas](https://datos-abiertos.chilecompra.cl/descargas) · [Condiciones](https://www.chilecompra.cl/terminos-y-condiciones-de-uso/) | Referencia de precios de compras públicas y posible señal para localizar proveedores por rubro. El acceso a las condiciones de compra publicadas depende del proceso y del comprador. |
| Alvi y Central Mayorista | Catálogos visibles gratuitamente con escalas por cantidad, packs y condiciones de socio según proveedor. Sin permisos de redistribución, frecuencia de un feed ni costo de acceso acordados. [Alvi](https://fe-browse-alvi-gcp-alvi-prod.alvi.cl/ofertas/especial-almacenero) · [Central Mayorista](https://www.centralmayorista.cl/ca/food-service/0024) | Para precios efectivos en Rancagua, evaluar cotizaciones directas y acuerdos de uso que indiquen vigencia, mínimos, IVA y entrega. La revisión no solicitó cotizaciones. |

O’Higgins sigue siendo la prioridad geográfica para nuevas fuentes. Hasta obtener cobertura autorizada, los datos de otras regiones conservan su origen y cualquier consulta local debe comunicar que no hay observaciones.

## Decisiones técnicas

La capa `experience` usa las observaciones existentes de `marketdata`. Las tablas de perfil, favoritos y listas guardan datos propios de cada usuario. SQLite conserva los precios originales y las migraciones de esta etapa añaden índices sin reescribir sus valores.

La búsqueda muestra 18 observaciones por página, de la semana más reciente con coincidencias. El detalle envía al gráfico hasta 52 observaciones de la misma serie dentro del mismo recurso anual. La variación usa el período observado inmediatamente anterior. Las comparaciones exigen la misma fuente, el mismo producto y grupo, la misma presentación y exactamente el mismo intervalo semanal. En las listas, el total suma el promedio de la observación seleccionada por la cantidad ingresada y conserva la semana y zona de cada artículo.

La calculadora de Negocios recibe dos escenarios opcionalmente en la misma petición. El capital inicial incorpora adquisición, transporte y gastos adicionales. La comisión se deduce del ingreso por ventas. El margen usa los ingresos brutos como denominador y la rentabilidad sobre inversión usa el capital inicial. El equilibrio divide los costos fijos por la contribución unitaria neta y redondea hacia arriba. Los importes se calculan con Decimal. La presentación redondea a pesos para facilitar la lectura.

Los cálculos de Negocios viven en un módulo independiente de la vista. Cuando se aprueben fuentes nuevas, sus adaptadores y su procedencia podrán incorporarse a `marketdata`. Las futuras consultas comerciales podrán usar ese catálogo de datos sin cambiar la calculadora.

En el servidor local de Django, con la caché caliente y cinco mediciones por ruta, las medianas fueron 13 ms para el inicio, 37 ms para buscar «arroz», 25 ms para un detalle con historial y 30 ms para Negocios. La búsqueda devolvió unos 14 KB de HTML y el detalle unos 13 KB. No se midió carga concurrente. Se cotejaron las 310.489 filas con el CSV oficial y `PRAGMA quick_check` respondió `ok`.

- Mantener el proyecto Django existente y comenzar con un monolito modular. `viralstock` concentra la configuración y `marketdata` concentra los datos de mercado y su procedencia. Los módulos de Ahorro y Negocios podrán consumir esos datos mediante servicios de consulta, sin depender del formato del proveedor externo.
- Modelar por separado las series agregadas y los futuros precios de sucursal. Una serie de referencia identifica fuente, semana, producto, unidad y ámbito geográfico y comercial. La base impide duplicados y exige que las fechas y los valores sean coherentes.
- Para ofertas, validar identidad del producto y su presentación, fecha, sucursal, disponibilidad y condiciones comerciales antes de comparar. En una canasta, informar cobertura y calcular comparaciones de totales con los artículos equivalentes disponibles.
- Incorporar adaptadores independientes por fuente tras validar permisos y muestras. Registrar la fecha observada, la fecha de importación y la procedencia al diseñar el flujo de carga. Mantener las pruebas con datos sintéticos en una base separada.
- Tratar las estimaciones de reventa como escenarios con costes y supuestos explícitos. Las señales de búsqueda o de publicidad pueden aportar contexto a la puntuación de una oportunidad.
