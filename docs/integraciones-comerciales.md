# Integraciones de datos comerciales

## Bacán · histórico operativo

Se verificó la publicación de Benjamin SV (Bacán), *Precios de supermercados en Chile: 76.581 productos de 7 cadenas, noviembre 2026*, v1.0.0. La ficha y el README publicados describen precios generales del catálogo en línea y declaran CC BY 4.0. Se cotejó el MD5 del archivo de Hugging Face con el publicado por Zenodo. El importador fija la revisión `0b48bd98ce790f6cd8c5aca8fb0e4d1c6d448391` y exige SHA-256 `ebca098bbb991dfdf07111bb73e3209f040dad093ee3779a8c532c8492e979c1`. [Publicación original](https://doi.org/10.5281/zenodo.24536923) · [Ficha de datos](https://huggingface.co/datasets/bacan/chile-supermarket-prices-2026-11) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La licencia permite reutilizar y adaptar la compilación, incluso comercialmente, con atribución y aviso de cambios. Se importan datos factuales publicados, identificadores y enlaces, con normalización de códigos y filtros expresos. No se extraen páginas de tiendas ni se incorporan imágenes, descripciones o promociones ajenas a la compilación. Los nombres se usan para identificar origen. La licencia de la compilación no delega permisos para recopilar nuevos datos de los comercios. El propio autor excluyó Tottus por sus términos. Mayorista 10 tampoco forma parte de la publicación.

Se incorporaron 76.581 observaciones de Alvi, aCuenta, Central Mayorista, Jumbo, Líder, Santa Isabel y Unimarc. Las fechas presentes son 21, 22 y 24 de noviembre de 2026. El modelo y la interfaz distinguen el archivo de las observaciones vigentes por tienda y ubicación. Retienen el SKU de cadena, EAN cuando existe, su procedencia, precio de lista si estaba informado, cantidad del pack o peso, fecha y URL. Se identifican los enlaces que el publicador reportó como 404 y no se revalidan mediante automatización. No se conoce la comuna o sucursal. El catálogo no acredita disponibilidad actual.

La comparación agrupa el EAN validado y separa el segmento minorista del mayorista. Exige código publicado por la cadena, venta por unidad y una observación que el dataset no marcara como 404 o explícitamente sin stock. Un código derivado del SKU de Líder puede consultarse en el histórico con esa etiqueta y queda fuera del cálculo. Hay 11.682 códigos comparables en el segmento minorista y 1.054 en el mayorista. El porcentaje es `100 × (precio observado ÷ menor precio de ese segmento − 1)`. Las capturas pueden tener fechas diferentes dentro de la instantánea, que se muestran por fila. Sin una segunda cadena admisible se muestran observaciones individuales. Los precios del archivo quedan fuera de adquisición vigente y ViralScore.

El administrador puede releer el mismo archivo verificado en **Fuentes y actualizaciones**. La operación es idempotente. Para importar una copia oficial local en Windows, con la configuración Django habitual activa:

```powershell
.\.venv\Scripts\python.exe manage.py import_bacan --file "C:\ruta\chile_supermarket_prices_2026-11.csv"
```

## Google Trends · carga oficial por el propietario

La ayuda oficial autoriza exportar para análisis y reutilizar sujeto a los términos del servicio, con cita. El valor es un índice de interés de búsqueda relativo, normalizado de 0 a 100, y puede cambiar al modificar los términos, geografía o intervalo. Esta integración no accede a endpoints internos ni automatiza la descarga. El CSV se carga desde el panel reservado a superusuarios. [Exportar y citar](https://support.google.com/trends/answer/4365538) · [Normalización](https://support.google.com/trends/answer/4365533) · [Términos](https://policies.google.com/terms?hl=es).

1. Abre Google Trends **Explorar**, selecciona Chile y un intervalo con resolución semanal, como últimos 12 meses, y elige entre uno y cinco términos de una categoría.
2. Descarga el CSV del gráfico **Interés a lo largo del tiempo** y copia el enlace de esa consulta con `geo=CL`. Verifica que su uso y difusión atribuidos se ajusten a los términos aplicables.
3. En **Mi perfil → Administrar fuentes → Google Trends**, sube el archivo original, selecciona la categoría, pega el enlace y confirma la revisión. No se necesita una cuenta externa de desarrollador para este flujo de exportación manual.

Se validan el encabezado en español o inglés, las series en Chile, cada fecha y el rango numérico. Se omiten valores `<1`, sin dato y semanas parciales para conservar índices exactos. La carga se identifica por SHA-256 y una repetición no duplica puntos. El Radar compara únicamente términos coescalados de la misma exportación y semanas presentes en ambos. El importador agrega categorías de accesorios para celulares, belleza, perfumes, mascotas, videojuegos y artículos virales a las existentes. El CSV oficial y su enlace siguen pendientes, por lo que hay cero puntos de Google Trends cargados. Su API histórica requiere aprobación para el alfa y queda fuera del flujo actual. [API oficial](https://developers.google.com/search/apis/trends).

## Mercado Libre Chile · preparación OAuth, pendiente de habilitar

La ruta de tendencias usa `/trends/MLC` con OAuth. El listado semanal entrega términos y enlaces. Los términos del programa limitan fines, almacenamiento y divulgación. En particular, restringen la divulgación a terceros que no son usuarios de Mercado Libre. Antes de conectar, confirma que tu aplicación puede realizar esta **consulta privada**. Una integración que almacene históricos, procese datos para usuarios externos o publique resultados requiere confirmación específica. El conector actual consulta y renderiza en el panel del propietario sin persistir ni enviar términos al Radar. [Tendencias](https://developers.mercadolibre.cl/en_us/manage-project-apps/trends) · [Términos Chile](https://developers.mercadolibre.cl/es_cl/terminos-y-condiciones).

1. Entra con tu cuenta principal de Mercado Libre Chile, completa la validación de titular si aparece y abre **Mis aplicaciones** en el DevCenter.
2. Crea la aplicación con propósito y descripción reales. Declara la consulta privada de tendencias y espera su revisión. Elige acceso de lectura, PKCE y acceso sin conexión si se habilita el refresco. Registra la URL HTTPS exacta de tu instalación que termina en `/cuenta/fuentes/mercadolibre/retorno/`. La guía exige HTTPS. La instancia HTTP local por sí sola no completa el flujo real.
3. En el entorno del proceso Django define `VIRALSTOCK_MELI_CLIENT_ID` con el App ID, `VIRALSTOCK_MELI_CLIENT_SECRET` con el secreto y `VIRALSTOCK_MELI_REDIRECT_URI` con el retorno exacto. El secreto se introduce de forma privada en el entorno del servidor. Solo es necesario comunicar el App ID, la URL pública y el alcance autorizado si se requiere asistencia.
4. En Django Admin documenta un origen con clave `meli`, enlace de términos, atribución, evidencia, fecha de revisión y vigencia. Una vez habilitado, usa **Vincular con OAuth**. La sesión valida `state` de un solo uso y PKCE S256. Los tokens viven en memoria del proceso y se pierde la vinculación al reiniciar. La renovación usa el token rotado. En despliegue HTTPS configura también el proxy para omitir la cadena de consulta en sus registros del retorno OAuth.

[Creación oficial de la aplicación](https://developers.mercadolibre.cl/crea-una-aplicacion-en-mercado-libre-es) · [OAuth, scopes y retorno](https://developers.mercadolibre.cl/autenticacion-y-autorizacion).

## Pricto · sandbox verificada, acceso real pendiente

1. Regístrate personalmente en [Pricto](https://pricto.dev/registro) con el plan Free de 100 créditos al mes y sin tarjeta. Copia tu key privada desde la [consola](https://pricto.dev/consola) y colócala directamente en `VIRALSTOCK_PRICTO_API_KEY` en el entorno privado del proceso Django.
2. Revisa [Términos](https://pricto.dev/terminos) y [precios y alcance del plan](https://pricto.dev/precios). El plan incluye visibilidad limitada y atribución obligatoria, con condiciones distintas para redistribución. Documenta los permisos del uso concreto en el origen de Django Admin de clave `pricto`. Deja `cache_minutes` en cero salvo que hayas confirmado permiso de almacenamiento temporal.
3. Desde el panel, consulta un GTIN. Antes de pedir precios, el conector verifica que la cuenta sea de entorno real, plan Free y cupo de 100, y usa su saldo informado. Cada llamada se limita a cinco créditos o menos mediante `max_credits`. El registro local reserva hasta 100 créditos en 31 días móviles, impide consultas duplicadas durante 24 horas y mantiene reservas si el consumo no pudo verificarse. No hay ruta para comprar créditos ni cambiar planes.
4. Las respuestas aprobadas se muestran solo al propietario con tienda, enlace original, fecha y atribución exigida. La caché opcional dura como máximo 30 minutos y vive en memoria. No hay publicación automática en el comparador ni persistencia de precios sin condiciones de uso y geografía verificadas. La sandbox usa un entorno y registro separados. Se comprobó con el GTIN de ejemplo del proveedor y devolvió tres filas sintéticas en memoria que no ingresaron al catálogo.

[Cuenta y saldo](https://pricto.dev/docs/api/get-account) · [Precios de producto](https://pricto.dev/docs/api/get-product-prices) · [Límites y cuotas](https://pricto.dev/docs/limites).

## Panel y diagnóstico

**Mi perfil → Administrar fuentes** muestra las observaciones y última fecha del archivo, cobertura, licencias, estado de autorización, errores de acciones manuales, saldo informado por Pricto y reservas del límite local. La tarea periódica existente de ODEPA conserva su configuración. El panel permite además una actualización explícita de ODEPA y muestra la última semana que realmente ingresó. Las tasas de INE siguen disponibles como contexto. Ningún índice de búsqueda ni precio histórico sustituye ventas verificadas, competencia o una cotización vigente al calcular ViralScore.

