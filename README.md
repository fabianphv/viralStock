<p align="center"><img src="static/brand.svg" width="64" height="64" alt="Logotipo de ViralStock"></p>

# ViralStock 2.0

![ViralStock. Compra inteligente. Vende mejor.](docs/banner.svg)

![Python](https://img.shields.io/badge/Python-3.14-3776AB) ![Django](https://img.shields.io/badge/Django-6.1-0C4B33) ![SQLite](https://img.shields.io/badge/SQLite-datos_locales-003B57) ![Estado](https://img.shields.io/badge/estado-portafolio-168065)

**ViralStock** es un proyecto Full Stack de portafolio que reúne referencias de precios, señales de búsqueda y datos de compras públicas de Chile. Su objetivo es ayudar a una persona a decidir qué investigar, qué cotizar y cuánto capital necesitaría para un escenario comercial. Cada resultado conserva la fecha, la procedencia y el alcance de los datos.

**Fabián Silva · Analista Programador, INACAP.** Proyecto personal que demuestra diseño de modelos relacionales, importación y validación de datos, desarrollo web responsive, autenticación, automatización en Windows y pruebas.

## Qué puedes explorar

| Área | Funcionalidades |
| --- | --- |
| Ahorro | Búsqueda y filtros territoriales, referencias semanales ODEPA, historial interactivo, precios mayoristas, comparación histórica por código de barras y cotizaciones privadas. |
| Negocios | Calculadora de rentabilidad, comparación de escenarios, estimación según presupuesto y cruces entre precios compatibles. |
| Compras públicas | Demanda institucional histórica, avisos de licitación y Compra Ágil comprobados, con enlaces a Mercado Público. |
| Radar | Series históricas e interés de búsqueda de Google Trends, alertas y evaluación ViralScore cuando existe evidencia suficiente. |
| Cuenta y administración | Registro, perfil, favoritos, listas, permisos, panel privado de fuentes y planes de demostración sin cobros. |

## Capturas

| Inicio | Ahorro |
| --- | --- |
| ![Inicio en escritorio](docs/screenshots/inicio-escritorio.png) | ![Buscador de precios](docs/screenshots/ahorro.png) |
| ![Inicio en modo oscuro](docs/screenshots/inicio-oscuro.png) | ![Radar comercial](docs/screenshots/radar.png) |

Consulta la [galería completa](docs/screenshots/README.md).

## Instalación local en Windows

Con Python 3.14 y PowerShell, abre la carpeta que contiene `manage.py`:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:VIRALSTOCK_DEBUG = '1'
$env:VIRALSTOCK_SECRET_KEY = .\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Abre **http://127.0.0.1:8000/**. Las variables se configuran en la terminal que ejecuta Django. [.env.example](.env.example) documenta las opciones. Django recibe variables de proceso y el ejemplo se incluye como referencia. En una instalación persistente conserva una clave privada estable con el mecanismo de secretos del entorno.

En otra terminal, configura las mismas variables de desarrollo. Estos comandos crean una cuenta local con contraseña solicitada de forma interactiva, cargan una muestra pública y ejecutan la suite:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py load_portfolio_demo --year 2026 --region 13
.\.venv\Scripts\python.exe manage.py test
```

La carga consulta el recurso oficial de ODEPA y requiere conexión. La región 13 ofrece una muestra con cobertura disponible. Las demás fuentes se activan individualmente siguiendo su documentación. El repositorio se distribuye con migraciones y código fuente. La base personal permanece fuera de la exportación.

## Arquitectura

Django organiza la lógica en tres aplicaciones. `marketdata` valida e importa precios ODEPA. `experience` implementa cuentas, búsqueda, calculadoras y navegación. `commerce` administra fuentes, históricos, Radar, cotizaciones y compras públicas. SQLite almacena los datos locales. La interfaz utiliza HTML, CSS y JavaScript. Waitress sirve las demostraciones aisladas. Una PWA ofrece recursos públicos sin conexión en un contexto seguro compatible.

Consulta los [diagramas y el modelo de datos](docs/portafolio-tecnico.md), el [manual de demostración](docs/demostracion-temporal.md) y la [guía de entrega a GitHub](docs/publicacion-github.md).

## Datos, atribución y alcance

- **ODEPA** publica referencias semanales al consumidor y observaciones mayoristas. Atribución CC a ODEPA. La ubicación del mercado puede diferir del origen del producto. [Precios al consumidor](https://datos.odepa.gob.cl/dataset/precios-consumidor) · [Precios mayoristas](https://datos.odepa.gob.cl/dataset/precios-mayoristas-de-frutas-y-hortalizas)
- **Bacán** publica el histórico de supermercados bajo CC BY 4.0. Cada observación mantiene su fecha de captura. [Conjunto original](https://huggingface.co/datasets/bacan/chile-supermarket-prices-2026-11)
- **Dirección ChileCompra** es la fuente de los archivos de compras públicas y los avisos. El acceso en vivo requiere ticket oficial. La ficha oficial establece las condiciones de participación. [API Mercado Público](https://www.chilecompra.cl/api/)
- **Google Trends** aporta interés de búsqueda. Se presenta por separado de las ventas y de la demanda institucional. [Uso y atribución de datos](https://support.google.com/trends/answer/4365538)

La cobertura municipal y por cadena depende de cada fuente. El comparador histórico exige coincidencias compatibles. Compra Ágil informa la región compradora. Los avisos vencidos o sin verificación reciente desaparecen de la consulta. La PWA requiere un contexto seguro y la demo por WiFi se ejecuta en modo anónimo. El correo de recuperación necesita configuración SMTP. Las integraciones experimentales conservan su código y se mantienen sujetas a permisos y disponibilidad.

## Seguridad y evolución

La aplicación utiliza permisos de Django, CSRF, validación de formularios y límites para operaciones sensibles. La demo copia un conjunto autorizado de tablas públicas a una base temporal. Las credenciales, cuentas reales, sesiones y respaldos se conservan fuera de la versión pública. El [informe previo a publicación](docs/publicacion-github.md) explica la exportación y los límites de la auditoría.

Las futuras mejoras incluyen ampliar la cobertura autorizada de precios, seguir perfeccionando la evaluación de cotizaciones y validar una infraestructura estable. [Roadmap](ROADMAP.md)
