# Plan de desarrollo

## Cierre de portafolio

- Versión local con instalación reproducible, exportación de código por lista permitida y documentación para reclutadores.
- Las integraciones experimentales quedan conservadas con sus condiciones vigentes. Se mantienen los límites de cobertura de supermercados, la verificación de avisos y los planes de demostración sin cobros.
- El envío a GitHub y cualquier publicación del servicio se reservan para una decisión posterior del propietario. La base local y los respaldos se conservan por separado.

## Validación comercial

- [x] Descubrimiento automático por región y comuna a partir de recepciones conformes de ChileCompra.
- [x] Presupuestos rápidos, escenarios ODEPA compatibles y cotizaciones privadas vigentes dentro del presupuesto.
- [ ] Medir si el historial ampliado y los escenarios se usan de forma recurrente antes de cobrar Negocios Premium.
- [ ] Incorporar referencias vigentes autorizadas para Rancagua y verificar la demo en dispositivos externos con autorización.

## ViralStock 2.0

- [x] Renovación de la interfaz compartida, del inicio, de la navegación móvil y de las tarjetas del Radar.
- [x] Ilustraciones SVG locales, comparación privada por unidad y presentación circular de ViralScore con datos suficientes.
- [x] Ajuste de caché pública PWA y preparación opcional de SQLite para transacciones de escritura en disco local.
- [ ] Obtener autorización para listas de precios vigentes por sucursal y un ticket gratuito de ChileCompra para validar la consulta de estados abiertos.
- [ ] Validar en Android e iOS físicos, probar SMTP real, comprobar restauración desde un medio independiente y repetir carga sostenida de escrituras antes de publicar.

## Cobertura territorial

- [x] Selectores generales con 16 regiones y 346 comunas, validados por código CUT.
- [x] Compras públicas con alcance regional y local, con actualización por los ZIP oficiales.
- [ ] Incorporar precios minoristas y mayoristas medidos en O’Higgins cuando haya fuentes autorizadas y automatizables.

## Demostración externa

- [x] Instancia desechable con fuentes públicas y cuentas ficticias, sin acceso a la administración.
- [x] Inicio y detención en Windows, Waitress y verificación local sin túnel.
- [ ] Autorizar una sesión pública temporal y comprobar TLS e instalación PWA desde Android e iOS externos.
- [ ] Validar infraestructura permanente, privacidad, recuperación y capacidad comercial antes de operar públicamente.

## Auditoría de lanzamiento

- [x] Pruebas de seguridad de cuentas, planes, caché privada y comparaciones históricas.
- [x] Copia privada y reinstalación en una restauración aislada.
- [ ] Validar un piloto limitado por concurrencia, con correo real, HTTPS y operación fuera de OneDrive.
- [ ] Resolver privacidad, recuperación fuera del equipo y condiciones de publicación para una operación comercial.
- [ ] Validar utilidad y disposición de pago con usuarios de prueba antes de publicar planes Premium de pago.

## Herramientas comerciales y publicación

- [x] Escenarios ODEPA con coincidencias locales, presupuesto y costos.
- [x] Carga masiva de ChileCompra con métricas por etapa, producto, rubro, región y mes.
- [x] Inicio con bajas de precios, señales de búsqueda, demanda pública, alertas y fechas.
- [x] PWA instalable con caché pública acotada y planes internos de prueba.
- [x] Respaldo SQLite verificado y rotación automática.
- [ ] Reunir dos años completos para medir estacionalidad y verificar una fuente de licitaciones abiertas.
- [ ] Validar persistencia, HTTPS, restauración remota y alcances del alojamiento antes de publicar.

## Comprobado

- [x] Configuración local sobre el proyecto existente y dependencias declaradas.
- [x] Base de datos SQLite y migraciones iniciales de procedencia y precios de referencia.
- [x] Evaluación documental de acceso y granularidad de fuentes oficiales.
- [x] Comprobaciones de Django, acceso de administración local y pruebas de integridad del modelo inicial.
- [x] Descarga y auditoría del recurso ODEPA 2026. Importación de 310.489 referencias semanales con atribución, validación e identificación de duplicados.
- [x] Consulta de referencias reales en la administración de Django y mecanismo semanal para el Programador de tareas de Windows.
- [x] Comprobación de cobertura para O’Higgins y Rancagua y revisión de alternativas por cadena, tendencias y mercados mayoristas.
- [x] Identidad visual con logotipo SVG, inicio adaptable, temas claro y oscuro e indicadores reales con atribución.
- [x] Primer flujo de Ahorro con búsqueda, filtros, paginación, historial, variación, comparaciones compatibles, calculadora de diferencia, favoritos y listas privadas.
- [x] Primer flujo de Negocios con presupuesto, costos, comisiones, ganancia, rentabilidad y comparación de escenarios.
- [x] Registro y cuenta con autenticación de Django, cambio de contraseña y recuperación validada con correo de prueba. Envío de correo real pendiente.
- [x] Índices adicionales, verificación de integridad de SQLite y pruebas de la interfaz pública.
- [x] Cotizaciones privadas, estimación de reventa y búsqueda por presupuesto, margen, zona y riesgo declarado.
- [x] Radar con contexto oficial del INE, mecanismo de carga autorizada y ViralScore con requisitos de evidencia.
- [x] Comparador por GTIN con controles de procedencia, canal, equivalencia y vigencia. Carga comercial pendiente.
- [x] Bandeja interna de alertas, preferencias y comando de actualización sin servicios externos.
- [x] Archivo autorizado de Bacán v1.0.0 con 76.581 precios históricos de siete cadenas, captura, procedencia, enlace y comparación por EAN.
- [x] Panel privado de fuentes, importación de CSV oficiales de Google Trends y comparación de series del mismo archivo. Primera carga oficial pendiente.
- [x] Conector de Pricto con control del plan Free, deduplicación y prueba de sandbox separada. OAuth de Mercado Libre Chile preparado y probado con respuestas de prueba.
- [x] Radar de Google Trends Chile con RSS oficial, clasificación automática conservadora, búsqueda, ranking por captura, favoritos y alertas internas.
- [x] Actualización horaria mediante el Programador de tareas de Windows.
- [x] ODEPA mayorista y ChileCompra OCDS operativos sin credenciales, con ingesta incremental diaria, consulta paginada y cobertura explícita.

## Pendiente

1. Obtener fuentes autorizadas para Rancagua, incluidos comercios y proveedores locales. Diseñar catálogo, sucursales, ofertas y comparación de canastas cuando exista detalle suficiente.
2. Priorizar convenios o recursos públicos con permiso comercial expreso para precios vigentes por sucursal. Evaluar cobertura del archivo abierto de órdenes de compra y medir el desempeño de ViralScore si se consiguen datos comparables de ventas y competencia. Las integraciones con créditos o credenciales externas quedan fuera del flujo principal.
3. Configurar entrega real de correo y ampliar el panel de usuario. Evaluar límites operativos antes de habilitar registros públicos.
4. Implementar permisos por plan cuando se defina qué incluye cada uno. Los pagos reales quedan para después de validar el sistema principal.
5. Incorporar PWA, completar pruebas de seguridad y carga, preparar PostgreSQL y producción. Publicar únicamente con autorización.

## Validación previa a la nueva demo móvil

- Avisos oficiales integrados al buscador. La primera sincronización con el ticket local verificó Compra Ágil en O’Higgins. La cobertura sigue sujeta al cierre de cada aviso, a la actualización del origen y a la cuota de ChileCompra.
- Referencias mayoristas por origen declarado O’Higgins e indicador de ubicación del mercado. Precios minoristas locales y cotizaciones automáticas de proveedores requieren una fuente vigente con permiso de reutilización.
- Descubrimiento reúne señales RSS nacionales, demanda pública y escenarios con costos verificables. Los datos de cada fuente conservan su alcance.
- Antes de comercializar, completar la prueba externa móvil autorizada, comprobar utilidad de las cotizaciones y validar infraestructura persistente, restauración y operación programada. Cobros desactivados.

