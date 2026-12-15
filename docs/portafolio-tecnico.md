# Arquitectura y operación

```mermaid
flowchart LR
    B[Navegador y PWA] --> D[Django: vistas y permisos]
    D --> E[experience: precios, cuentas y calculadoras]
    D --> C[commerce: históricos y oportunidades]
    E --> S[(SQLite)]
    C --> S
    T[Programador de Windows] --> I[Comandos Django]
    F[ODEPA, ChileCompra y Google Trends] --> I
    I --> V[Validación y deduplicación]
    V --> S
    S --> P[Copia pública temporal]
    P --> W[Waitress]
    W --> B
```

## Modelo de datos

El diagrama resume las relaciones principales. Los modelos y migraciones de cada aplicación definen el esquema completo.

```mermaid
erDiagram
    DATA_SOURCE ||--o{ WEEKLY_REFERENCE_PRICE : publica
    COMMERCIAL_SOURCE ||--o{ HISTORICAL_RETAIL_PRICE : atribuye
    COMMERCIAL_SOURCE ||--o{ TREND_SERIES : atribuye
    TREND_SERIES ||--o{ TREND_OBSERVATION : registra
    PROCUREMENT_ARCHIVE ||--o{ PROCUREMENT_METRIC : agrega
    PROCUREMENT_ARCHIVE ||--o{ PUBLIC_TENDER : contiene
    USER ||--o| PROFILE : configura
    USER ||--o{ SHOPPING_LIST : crea
    SHOPPING_LIST ||--o{ SHOPPING_ITEM : contiene
    USER ||--o{ FAVORITE : guarda
    WEEKLY_REFERENCE_PRICE ||--o{ FAVORITE : referencia
    USER ||--o{ PRIVATE_QUOTE : registra
    USER ||--o| TRIAL_PLAN : recibe
    RSS_TREND ||--o{ RSS_FAVORITE : referencia
    USER ||--o{ RSS_FAVORITE : guarda
```

`ActivePublicNotice` conserva el código, plazo y última comprobación de un aviso. `SourceRun` registra resultados y bloqueos de cuota. Las cotizaciones y preferencias se consultan por propietario. Los importadores usan restricciones únicas, validación y actualizaciones idempotentes.

## Módulos y decisiones

| Componente | Responsabilidad |
| --- | --- |
| `marketdata` | Valida el CSV de ODEPA, atribuye el recurso original y guarda referencias semanales. |
| `experience` | Ejecuta búsqueda, navegación territorial, autenticación, calculadoras y funciones de cuenta. |
| `commerce` | Compara referencias, administra fuentes, calcula escenarios, analiza compras públicas y vincula señales de tendencia. |
| `viralstock` | Configura Django, políticas de seguridad, rutas y servidor de demostración aislado. |
| `scripts` | Programa importaciones, verifica la demo, crea respaldos privados y exporta el portafolio. |

El motor de escenarios exige coincidencia de variedad, calidad, localidad y semana, además de una presentación convertible a kilos. Calcula capital a partir de los costos declarados, descuenta comisiones y merma y selecciona resultados cuyo capital cabe en el presupuesto. La demanda institucional y los avisos se muestran por separado. [Algoritmo y caso Rancagua](revision-comercial.md)

ViralScore usa evidencia comercial compatible y deja el resultado sin puntuación cuando faltan elementos mínimos. El interés de Google Trends se mantiene separado de ventas, montos adjudicados y precios observados. [Modelo de ViralScore y validación](radar-viralscore-y-validacion.md)

## Manual de uso

1. En **Ahorro**, elige producto, región y comercio. Abre una referencia para recorrer el historial. El comparador por cadena utiliza registros históricos y un código de barras exacto cuando hay productos compatibles.
2. En **Negocios**, introduce presupuesto, cantidades, costos, precio de venta y gastos. En **Escenarios y compras públicas**, selecciona ubicación y consulta las bases oficiales antes de cotizar.
3. En **Radar**, filtra por nombre o categoría y revisa la fuente y la métrica antes de interpretar un cambio.
4. Con una cuenta local se pueden guardar favoritos y listas. El propietario puede gestionar fuentes desde su panel privado. La demo WiFi usa datos públicos y cálculos anónimos.

## Operación y pruebas

- [Instalación local y pruebas](../README.md#instalación-local-en-windows)
- [Fuentes, importación y condiciones](integraciones-comerciales.md)
- [Automatización y respaldos](fuentes-abiertas-y-operacion.md)
- [Demostración y PWA](demostracion-temporal.md)
- [Auditoría de seguridad y rendimiento](auditoria-lanzamiento.md)
- [Exportación de portafolio y revisión final](publicacion-github.md)
