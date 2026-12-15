# Google Trends Chile · RSS oficial

Verificación del 13 de diciembre de 2026 en horario de Chile. Google documenta el RSS como formato de exportación de Tendencias actuales. Su ayuda permite reutilizar información de Trends con atribución y sujeción a los términos generales. Se verificaron las instrucciones del host y una respuesta HTTP 200 del canal para Chile. Cada actualización comprueba nuevamente sus instrucciones de acceso y se detiene si la ruta deja de estar permitida. La consulta lee el XML oficial. Se conservan solo el término clasificado, la hora de publicación, la hora de captura y el tramo de volumen publicado; el clasificador agrega la categoría. Quedan fuera las imágenes, artículos y demás contenido de terceros. [Exportación RSS](https://support.google.com/trends/answer/3076011?hl=es) · [Atribución](https://support.google.com/trends/answer/4365538?hl=es) · [Términos](https://policies.google.com/terms?hl=es) · [Instrucciones del host](https://trends.google.com/robots.txt) · [RSS Chile](https://trends.google.com/trending/rss?geo=CL).

## Metodología

- La clasificación usa palabras y frases de producto para perfumes, accesorios de celular, belleza, mascotas, videojuegos, tecnología, hogar, ropa y artículos virales. Rechaza señales que contienen indicios de deportes, política, noticias o sucesos. También descarta consultas que carecen de un indicio de producto. Es un filtro conservador; puede omitir marcas nuevas o aceptar menciones ambiguas. Las categorías son una inferencia de ViralStock.
- La clave del término se normaliza para ignorar diferencias de mayúsculas, acentos y puntuación. La misma publicación conserva una sola fila por término. Si el canal emite el término favorito con una fecha posterior, genera una alerta interna por cuenta y evento. Repetir una captura no vuelve a enviar la alerta.
- El ranking ordena el mínimo aproximado publicado por Google dentro de una misma captura del RSS nacional. Dos mínimos iguales comparten posición. Los elementos sin volumen utilizable se muestran sin posición. No se comparan capturas entre sí ni se infiere crecimiento desde el mínimo.
- El RSS indica popularidad de búsqueda coyuntural. Las series del CSV representan índices históricos coescalados por exportación. ViralScore mantiene sus requisitos de ventas y competencia verificadas.

## Actualización local

El Programador de tareas de Windows ejecuta `refresh_google_rss` cada hora con la sesión del usuario abierta. Si el equipo está apagado o no dispone de Internet, la hora mostrada sigue siendo la de la última captura exitosa. Una captura sin candidatas puede ser válida. Los errores se registran en **Mi perfil → Administrar fuentes**. La actualización de ODEPA sigue en su propia tarea.

## Acceso a la API oficial

Abre [Google Trends API Alpha](https://developers.google.com/search/apis/trends) y elige **Apply for the alpha**. Completa tú el formulario oficial con tu cuenta y describe el caso de monitoreo de productos en Chile, los períodos de análisis y el uso de los resultados. Google evalúa solicitudes; el acceso no es general. La documentación indica hasta cinco años de datos y escalas coherentes entre consultas. Cuotas, condiciones aplicables al proyecto y disponibilidad gratuita deben confirmarse antes de configurar la API. El RSS funciona sin esperar esa aprobación.

