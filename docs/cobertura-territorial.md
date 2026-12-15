# Cobertura territorial y fuentes para O’Higgins

## Ubicaciones

El catálogo local reúne 16 regiones y 346 comunas. Contiene códigos y nombres de la capa SUBDERE servida por el MOP, sin geometrías. Se añadió Antártica, código 12202, documentado por el INE y ausente en esa capa. Rancagua usa el CUT 06101 y O’Higgins tiene 33 comunas en el catálogo. [SUBDERE](https://www.subdere.gov.cl/documentacion/c%C3%B3digos-%C3%BAnicos-territoriales-actualizados-al-06-de-septiembre-2018) · [IDE MOP](https://rest-sit.mop.gob.cl/arcgis/rest/services/INTEROP/SERVICIO_DPA/MapServer/1) · [INE, apéndice CUT](https://www.ine.gob.cl/docs/default-source/ira/metadatos/2023/ira-formulario-2023.pdf#page=23).

El perfil guarda el CUT de la comuna. El comparador y las cotizaciones mantienen sus nombres de comuna en los registros existentes y validan la región en nuevas solicitudes. El filtro de Ahorro conserva las zonas que declara realmente ODEPA, ya que esos sectores estadísticos no equivalen necesariamente a comunas. Seleccionar una ubicación general no modifica la cobertura de una fuente.

## Compras públicas disponibles localmente

La actualización masiva diaria existente ahora calcula agregados locales además de los regionales. En licitaciones usa `ComunaUnidad`. En órdenes de compra usa `CiudadUnidadCompra` si el nombre coincide con la comuna oficial de la región de la unidad compradora, tras normalizar mayúsculas y tildes. Las ubicaciones vacías, ambiguas o sin coincidencia siguen solo en el agregado regional. Los dos niveles se consultan por separado para evitar duplicar totales. El proceso conserva solo los agregados y no guarda nombres, identificadores fiscales ni direcciones de proveedores. [ChileCompra, descargas](https://datos-abiertos.chilecompra.cl/descargas).

En **Negocios → Demanda pública**, selecciona **O’Higgins → Rancagua** y la etapa que quieres consultar. La ubicación corresponde a la unidad compradora. Describe demanda institucional observada y carece de información suficiente para identificar dónde se entregó el producto, una venta a consumidores o un precio de supermercado.

En los archivos de órdenes de octubre y noviembre de 2026, el filtro Rancagua devuelve 3.606 y 2.930 líneas con recepción conforme, respectivamente. Para toda O’Higgins, los mismos meses registran 11.655 y 9.822 líneas en esa etapa. Los meses corresponden al archivo de envío de la orden.

La carga inicial reprocesó cinco archivos oficiales y produjo 300.475 agregados locales con 329 CUT distintos. El número de comunas seleccionables se mantiene en 346. La cobertura efectiva depende de las etapas, los productos y el período consultados.

## Cobertura por módulo

| Fuente | Alcance comprobado y uso |
| --- | --- |
| ODEPA consumidor y mayorista | Los conjuntos revisados no incluyen mediciones en O’Higgins. El origen agrícola de un producto no es la ubicación del mercado que informó el precio. Los módulos mantienen la consulta de sus regiones cubiertas y avisan cuando se elige una región sin datos. [Consumidor](https://datos.odepa.gob.cl/dataset/precios-consumidor) · [Mayorista](https://datos.odepa.gob.cl/dataset/precios-mayoristas-de-frutas-y-hortalizas). |
| Comparador de supermercados y Bacán | El comparador vigente necesita una fuente autorizada con comuna y sucursal comprobadas. Bacán sigue disponible como histórico general en línea y no se asigna a Rancagua. |
| SERNAC | Cotizadores oficiales consultables, con campañas estacionales y filtros por comuna. Se enlazan como consulta externa. No se verificó una descarga recurrente con autorización comercial para alimentar el comparador. [Herramientas de SERNAC](https://www.sernac.cl/portal/619/w3-propertyvalue-66629.html). |
| Transparencia municipal | La Municipalidad de Rancagua publica información institucional. No se verificó un flujo periódico de precios minoristas reutilizable. [Transparencia municipal](https://transparencia.rancagua.cl/). |
| INE O’Higgins | La publicación regional incluye comercio e índices de ventas de supermercados. Se documenta como contexto regional. Sus índices no proporcionan precios por producto, comuna o sucursal. [Estadísticas regionales](https://regiones.ine.gob.cl/ohiggins/estadisticas-regionales). |
| Comisión Nacional de Energía | El portal declara acceso gratuito a datos de combustibles, con registro y token. Se conserva como consulta externa. No se configuraron credenciales ni se incorporó una fuente de combustible como precio de alimentos. [API CNE](https://api.cne.cl/) · [Precios de combustibles](https://apidocs.cne.cl/combustibles-liquidos-23961818e0). |
| Radar y escenarios | El RSS de Trends cubre Chile a escala nacional. Los escenarios requieren referencias mayoristas y minoristas compatibles de una misma localidad y período. Elegir O’Higgins no convierte una señal nacional ni un precio de otra región en un dato local. |
