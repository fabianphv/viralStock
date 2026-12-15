# Decisiones comerciales, operación y publicación

La [auditoría de lanzamiento](auditoria-lanzamiento.md) actualiza la validación, los respaldos y las condiciones del piloto.

## Oportunidades y cobertura

El motor exige producto, variedad, calidad, ubicación y período compatibles entre el promedio mayorista diario por presentación y el promedio minorista semanal por kilo de ODEPA. Considera observaciones minoristas de hasta 14 días y presentaciones cuyo peso en kilos está declarado. El vínculo explícito entre mercados y zonas cubre Arica, La Serena, La Calera, Talca y Puerto Montt cuando hay coincidencias. Rancagua carece de referencias locales en este motor.

El capital suma adquisición, transporte y otros gastos ingresados. Los ingresos se estiman sobre kilos utilizables después de la merma y la comisión se aplica a la venta. Se ordenan escenarios de excedente positivo dentro del presupuesto. La ficha incluye origen, kilos para cubrir costos y sensibilidad al máximo mayorista y mínimo minorista observados, además de la variación minorista comparable. Hay que verificar stock, un precio negociado y volumen de venta antes de invertir.

Bacán ofrece históricos por código de barras. Google Trends refleja interés de búsqueda y distingue RSS de las series semanales. ChileCompra documenta actividad institucional. Se muestran para investigación comercial y quedan fuera del margen calculado porque faltan equivalencias verificadas con producto, unidad, lugar y período de ODEPA.

## ChileCompra

La ingesta usa los [archivos masivos oficiales](https://datos-abiertos.chilecompra.cl/descargas) y sigue el [instructivo de descarga](https://transparenciachc.blob.core.windows.net/oc-da/Instructivo_descargar_historico_OC_LIC.pdf) y las [condiciones de ChileCompra](https://www.chilecompra.cl/terminos-y-condiciones-de-uso/). La muestra anterior OCDS sigue consultable.

- El análisis distingue órdenes enviadas o aceptadas, recepción conforme reportada por el comprador y adjudicaciones con ofertas seleccionadas. La recepción publicada no acredita pago.
- La unidad determina si las cantidades se pueden sumar. Los montos CLP usan el neto por línea de orden o el monto publicado por línea adjudicada. Las cantidades de líneas y los montos de etapas diferentes se consultan por separado. La región corresponde a la unidad compradora.
- El mes del archivo corresponde al envío o publicación. Puede diferir del mes de adjudicación o recepción. La estacionalidad requiere dos años completos con datos bajo los filtros y calcula la participación media de cada mes dentro de su año.
- Para mostrar licitaciones futuras se exige estado oficial publicado, cierre en días futuros y una antigüedad menor o igual a 24 horas del archivo remoto. El ZIP de diciembre inspeccionado carecía de ese estado. La ficha de Mercado Público es la referencia para confirmar vigencia antes de ofertar. Los ZIP locales quedan excluidos de esta sección y su fecha representa el archivo local.

## Actualización y respaldo

La tarea **ViralStock - Mercado abierto** verifica el mes cerrado de órdenes y licitaciones cada siete días, las licitaciones del mes vigente a diario y añade un ZIP histórico faltante por ejecución hasta cubrir doce meses cerrados. Permite ampliar el historial con `python manage.py import_procurement_archive oc AAAA-MM` o el tipo `lic`. La ruta individual sigue disponible mediante `python manage.py refresh_public_market --source procurement`.

Windows ejecuta esta tarea en una sesión interactiva del propietario y con las condiciones de energía configuradas. La carga inicial verificada procesó 1.209.390 líneas de cinco ZIP y guardó 215.448 grupos. El panel conserva hasta cinco minutos en memoria los resúmenes públicos sin filtros.

El importador comprueba versión y tamaño, carga por bloques a SQLite temporal y reemplaza solo el agregado de la misma fuente y mes dentro de una transacción. El panel de fuentes registra los fallos. Los ZIP de órdenes observados pesan aproximadamente 100–110 MB comprimidos.

`python manage.py backup_viralstock` crea una copia consistente y ejecuta `PRAGMA quick_check`. La tarea diaria comprueba si corresponde una copia semanal y mantiene tres ranuras rotativas. En Windows usa `%LOCALAPPDATA%\ViralStock\Respaldos`. Los archivos contienen datos privados. La recuperación ante pérdida del equipo requiere otra ubicación de copia con acceso restringido.

## PWA y niveles internos

La app dispone de manifest, iconos propios y Service Worker. Su caché se limita a recursos estáticos enumerados y a un resumen JSON público solicitado sin credenciales. Una pantalla offline pública ofrece fechas previamente descargadas. Los formularios, alertas, cuentas y cotizaciones quedan fuera de la caché. En un dominio remoto se requiere HTTPS. [Criterios de instalación](https://web.dev/articles/install-criteria).

| Plan | CLP mensuales provisionales | Comparaciones | Meses ChileCompra | Escenarios |
| --- | ---: | ---: | ---: | ---: |
| Gratuito | $0 | 8 | 2 | 5 |
| Ahorro Premium | $990 | 30 | 2 | 5 |
| Negocios Premium | $2.990 | 8 | 36 | 24 |
| Premium completo | $3.490 | 30 | 36 | 24 |

Los máximos dependen de la cobertura. Un superusuario puede asignar pruebas con vencimiento.

## Publicación a costo inicial cero

| Alternativa | Límites y resultado |
| --- | --- |
| Equipo propio | Django, SQLite y el calendario funcionan localmente. La disponibilidad, transferencia y continuidad dependen del equipo, la energía y el enlace a internet. Publicar exige servidor de producción, HTTPS y recuperación comprobada. |
| PythonAnywhere gratuito | Una aplicación y un trabajador, 512 MiB de disco, 100 segundos de CPU, caducidad de la app tras un mes y acceso de red limitado. Las cuentas nuevas carecen de tarea programada gratuita. La base y la rotación de copias excederían la cuota. [Límites](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/). |
| Render gratuito | Suspensión por inactividad, disco efímero y cuotas de salida. El Postgres gratuito caduca a los 30 días. La combinación no sostiene la persistencia y calendario requeridos. [Límites](https://render.com/docs/free). |
| Cloudflare Workers y D1 gratuitos | Django requiere adaptación. Workers admite 100.000 solicitudes diarias, 50 subsolicitudes por solicitud y 10 ms de CPU por ejecución HTTP o programada. D1 admite 500 MB por base, 50 consultas por invocación y cuotas diarias de filas. La ingesta requiere procesamiento separado. [Django](https://developers.cloudflare.com/workers/languages/python/packages/django/) · [Workers](https://developers.cloudflare.com/workers/platform/limits/) · [D1](https://developers.cloudflare.com/d1/platform/limits/). |
| Oracle Always Free | Recursos persistentes según disponibilidad, posible recuperación de instancias inactivas y verificación de alta que puede requerir tarjeta. [Condiciones](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm). |

Antes de contratar o publicar se necesita verificar el uso comercial bajo el plan escogido, sus límites de red y el calendario en la región elegida. Esta etapa se ejecutó localmente.

La comprobación `manage.py check --deploy` detecta dos requisitos aún pendientes: un backend de correo apto para producción para recuperar contraseñas y configurar HSTS una vez verificado HTTPS. Verifica también una restauración fuera del equipo y mide concurrencia durante una importación antes de abrir el servicio a clientes.

La validación local incluyó las pruebas automatizadas de Django, una ejecución del programador de Windows y navegación sin servidor en Chrome. Chrome mostró el resumen público guardado y la ruta de alertas quedó inaccesible.
