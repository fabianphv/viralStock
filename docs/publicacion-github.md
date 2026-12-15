# Entrega de portafolio y revisión previa a GitHub

`scripts/export-portfolio.py` selecciona código, migraciones, requisitos, recursos visuales y documentación. Rechaza rutas personales, patrones de secretos, enlaces fuera del árbol y archivos mayores de 8 MiB. Excluye bases, entornos virtuales, configuraciones privadas, registros y respaldos. La búsqueda estática de patrones se complementa con la revisión visual de las imágenes. La copia completa contiene datos privados y se conserva fuera de la carpeta pública.

Las capturas usan datos comerciales públicos y una cuenta administrativa ficticia sin datos de contacto. Las credenciales de autenticación y de fuentes se configuran por fuera de la exportación. Los controles de Django incluyen CSRF, permisos y aislamiento de datos por cuenta.

## Recuperación privada

Mantén el ZIP de respaldo en una carpeta privada y usa una carpeta nueva y separada para extraerlo. Instala las dependencias y configura una clave de desarrollo en esa copia. Antes de sustituir una instalación, verifica la base restaurada con estos comandos desde el directorio extraído.

```powershell
python -c "import sqlite3; db=sqlite3.connect('db.sqlite3'); print(db.execute('PRAGMA integrity_check').fetchall()); print(db.execute('PRAGMA foreign_key_check').fetchall())"
python manage.py check
```

SQLite debe responder `[('ok',)]` y una lista vacía de inconsistencias referenciales. El ZIP de cierre fue comprobado y su base se restauró temporalmente con las mismas cantidades de referencias ODEPA, históricos Bacán, observaciones Google Trends y agregados ChileCompra. La clave, el ticket cifrado del perfil y otras credenciales se administran por separado.

## Licencias

Django, asgiref y sqlparse usan BSD de tres cláusulas. tzdata declara Apache 2.0 y Waitress usa ZPL 2.1. Se instalan como dependencias. Los datos conservan la atribución y condiciones de las fuentes indicadas en el README. Solo se exportan capturas de la interfaz y recursos gráficos originales.

MIT es una opción si el titular quiere permitir reutilización y distribución del código propio. La elección debe declarar el alcance y respetar las licencias de terceros. Este cierre deja la decisión al titular. [Licencia de Django](https://docs.djangoproject.com/en/dev/faq/general/#how-is-django-licensed) · [Licencia de Waitress](https://github.com/Pylons/waitress/blob/main/LICENSE.txt)

## Resultados del cierre

- La instalación aislada se creó con Python 3.14 y los requisitos fijados. `pip check` pasó, se aplicaron todas las migraciones desde una base vacía, no quedaron cambios de esquema sin migrar y pasaron 60 pruebas automatizadas. La carga pública de ODEPA importó 65.771 referencias de la Región Metropolitana en la copia de verificación.
- Inicio, buscador, registro, ingreso, manifest y service worker respondieron HTTP 200 en la instalación aislada. Las pruebas automatizadas cubren permisos, sesiones, protección CSRF, comparadores, escenarios y fuentes. La captura móvil usa una vista de 390 píxeles en Edge. La instalación en un teléfono externo queda fuera del cierre local.
- Sobre la base completa, las consultas locales de Inicio, Ahorro, Radar, Escenarios y Demanda pública requirieron entre 5 y 15 consultas SQL y demoraron entre 40 y 808 ms en una muestra por página. La medición es local y de una sola solicitud por ruta.
- El registro más reciente del RSS fue satisfactorio. La última ejecución de la tarea de ChileCompra no terminó correctamente. Hay una importación anterior de Compra Ágil comprobada y la captura actual muestra el estado sin avisos vigentes confirmados. Consultar la API en vivo depende del servicio, del ticket y de su límite de solicitudes.
- El chequeo de despliegue de Django detectó correo desactivado mediante el backend de desarrollo y HSTS sin habilitar. El perfil de portafolio está preparado para ejecución local. Un despliegue público requiere un dominio con HTTPS estable y una decisión sobre el backend de recuperación de contraseña antes de habilitar cuentas públicas.

## Preparación local y publicación posterior

Instala Git for Windows con el instalador oficial y gratuito. En una terminal nueva, confirma `git --version`. Desde el proyecto original, crea una carpeta pública separada. [Instalador oficial](https://git-scm.com/install/windows)

```powershell
$entrega = Join-Path $env:USERPROFILE 'ViralStock-portafolio'
.\.venv\Scripts\python.exe scripts\export-portfolio.py $entrega
Set-Location $entrega
git init -b main
git add --dry-run -- .
git status --short --untracked-files=all
```

Copia tu dirección privada `noreply` desde los ajustes de correo de GitHub. Configura el autor e inspecciona el primer commit.

```powershell
git config user.name 'Fabián Silva'
$correoGitHub = Read-Host 'Dirección noreply de GitHub'
git config user.email $correoGitHub
git add -- .
git diff --cached --name-only
git diff --cached --stat
git commit -m 'ViralStock 2.0 para portafolio'
```

Cuando decidas publicar, crea un repositorio vacío en GitHub y copia su URL HTTPS. Desde la carpeta exportada ejecuta los siguientes comandos. Git Credential Manager te solicitará iniciar sesión si hace falta. [Procedimiento oficial de GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)

```powershell
$urlRepositorio = Read-Host 'URL HTTPS del repositorio de GitHub'
git remote add origin $urlRepositorio
git remote -v
git push -u origin main
```
