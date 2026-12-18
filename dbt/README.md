# Proyecto dbt 2

Transforma los datos crudos que Airbyte deja en MotherDuck (base `db_fuzzy_factory`, esquema `main`) en vistas de staging y tablas para el negocio. Requiere que la carga de Airbyte ya haya corrido ([`airbyte/README.md`](../airbyte/README.md)). Prefect lo ejecuta cada día ([`prefect/README.md`](../prefect/README.md)); aquí se usa a mano.

```
dbt/
├── models/staging/   # vistas stg_* (esquema main_staging)
├── models/marts/     # tablas fct_* y obt_* (esquema main_marts)
├── tests/            # tests singulares
├── profiles.yml      # conexión a MotherDuck
└── packages.yml      # paquete dbt_expectations (se instala con dbt deps)
```

## Instalación

dbt 2 es un binario único (motor en Rust), no un paquete de Python. Por eso el entorno de uv no incluye dbt: hay un solo comando `dbt` y no lo tapa una versión 1.x del entorno virtual.

```bash
# Linux, macOS o WSL; otras opciones en https://docs.getdbt.com/docs/local/install-dbt
curl -fsSL https://public.cdn.getdbt.com/fs/install/install.sh | sh -s -- --update
dbt --version
```

## Conexión

`profiles.yml` vive en esta carpeta (dbt lo busca en el directorio actual) y lee el token con `env_var('MOTHERDUCK_TOKEN')`. Carga `.env` en tu terminal y ejecuta dbt desde aquí:

```bash
set -a && source ../.env && set +a
cd dbt
dbt debug     # comprueba la conexión a MotherDuck
dbt deps      # instala los paquetes de packages.yml
```

(El flujo de Prefect carga `.env` solo.)

## Uso

```bash
dbt build                      # construye y testea todo, en orden
dbt build --select staging     # solo staging (o marts)
dbt test                       # solo los tests
dbt docs generate && dbt docs serve
```

`dbt build` reemplaza a `dbt run` + `dbt test`: si un test falla, no se construye lo que depende de ese modelo.

## Migración a dbt 2

| Error | Causa | Arreglo |
|-------|-------|---------|
| `dbt1159` | Parámetros de un test fuera de `arguments:` | Mover `values` bajo `arguments:` en `_stg__models.yml` |
| `dbt1308` | La base `airbyte_curso` no existe | Usar `db_fuzzy_factory` en `profiles.yml` y `_sources.yml` |

`package-lock.yml` quedó en el formato de dbt 2. Para revisar un proyecto propio antes de migrarlo: `dbt parse --show-all-deprecations`. Para corregir lo automático: `uvx dbt-autofix deprecations --dry-run` (con Python 3.14, `uvx --python 3.12 dbt-autofix ...`).

## Modelos

Los conteos son los de la carga completa y coinciden con los CSV de [`mysql/README.md`](../mysql/README.md#2-descargar-los-datos-de-kaggle): los modelos de staging no filtran filas.

### Staging (views)

| Modelo | Descripción |
|--------|-------------|
| `stg_sessions` | Sesiones web limpias (~473K registros) |
| `stg_pageviews` | Pageviews (~1,2M registros) |
| `stg_orders` | Órdenes con margen calculado (~32K registros) |
| `stg_order_items` | Items con nombre de producto (~40K registros) |
| `stg_refunds` | Reembolsos (~1,7K registros) |

### Marts (tables)

| Modelo | Descripción |
|--------|-------------|
| `fct_daily_sales` | Métricas diarias (sessions, orders, revenue, conversion) |
| `fct_channel_performance` | Performance por canal/campaña |
| `fct_product_performance` | Performance por producto |
| `obt_orders_enriched` | One Big Table con todo el contexto de cada orden |

## Métricas de negocio

- **Conversion Rate**: `orders / sessions * 100`
- **Margin**: `price_usd - cogs_usd`
- **AOV (Average Order Value)**: `revenue / orders`
- **Revenue per Session**: `revenue / sessions`
- **Refund Rate**: `refunds / units_sold * 100`
