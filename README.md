# Maven Fuzzy Factory ELT Pipeline

Pipeline ELT de datos para el ecommerce Maven Fuzzy Factory: sesiones web, pageviews, órdenes, ítems y reembolsos de una tienda online. Los datos salen de MySQL, los copia Airbyte a MotherDuck, los transforma dbt 2, los muestra Metabase y Prefect orquesta todo cada día.

Este README da la vista general y el orden de instalación. Cada carpeta tiene su propio README con el detalle técnico.

## Arquitectura

```mermaid
flowchart LR
    subgraph origen["1 · Origen"]
        mysql[("MySQL<br/>tienda online")]
    end

    subgraph carga["2 · Extracción y carga"]
        airbyte["Airbyte<br/>sync de la conexión"]
    end

    subgraph dwh["3 · MotherDuck · db_fuzzy_factory"]
        raw[("main<br/>datos crudos")]
        stg[("main_staging<br/>vistas stg_*")]
        marts[("main_marts<br/>tablas fct_* y obt_*")]
        raw -->|dbt| stg -->|dbt| marts
    end

    subgraph bi["4 · Consumo"]
        metabase["Metabase<br/>dashboards"]
    end

    prefect{{"Prefect<br/>todos los días a las 6:00"}}

    mysql --> airbyte --> raw
    marts --> metabase
    prefect -. "paso 1: sync" .-> airbyte
    prefect -. "paso 2: dbt build" .-> dwh

    classDef fuente fill:#e8eefc,stroke:#4a6fd3,color:#16254d
    classDef carga fill:#fff1dc,stroke:#d9892b,color:#4a2c06
    classDef datos fill:#e3f5ea,stroke:#2f9e62,color:#0d3a22
    classDef bi fill:#f3e8fb,stroke:#8a4fc7,color:#2e1348
    classDef orq fill:#fde7e7,stroke:#d04a4a,color:#4d1313
    class mysql fuente
    class airbyte carga
    class raw,stg,marts datos
    class metabase bi
    class prefect orq
```

| Etapa | Herramienta | Qué hace | Dónde está |
|-------|-------------|----------|------------|
| Origen | MySQL | Sesiones web, pageviews, productos, órdenes, ítems y reembolsos | [`mysql/`](mysql/README.md) |
| Carga | Airbyte | Copia las tablas tal cual a MotherDuck (esquema `main`) | [`airbyte/`](airbyte/README.md) |
| Transformación | dbt 2 | Limpia (`main_staging`) y modela (`main_marts`) | [`dbt/`](dbt/README.md) |
| Almacén | MotherDuck | DuckDB en la nube; base `db_fuzzy_factory` | `MOTHERDUCK_TOKEN` en `.env` |
| Orquestación | Prefect | Corre Airbyte y después dbt, cada día a las 6:00 | [`prefect/`](prefect/README.md) |
| Consumo | Metabase | Dashboards sobre `main_marts` | [`metabase/`](metabase/README.md) |

## Estructura del repositorio

Cada carpeta con servicio o código tiene su README:

```
.
├── airbyte/                  # instalación y conexión  → airbyte/README.md
├── dbt/                      # proyecto dbt 2          → dbt/README.md
├── prefect/                  # flujo Airbyte → dbt     → prefect/README.md
├── mysql/                    # MySQL de origen y carga → mysql/README.md
├── metabase/                 # dashboards y CLI mb     → metabase/README.md
├── skills/                   # sobre las skills        → skills/README.md
├── .agents/skills/           # skill metabase-cli (la leen Codex, Copilot, etc.)
├── .claude/skills/           # enlace a la skill para Claude Code
├── pyproject.toml, uv.lock   # dependencias de Python (uv); versión en .python-version
└── .env.example              # variables de entorno (copiar a .env)
```

## Requisitos previos

| Necesitas | Para qué |
|-----------|----------|
| Linux, macOS o WSL | Todos los comandos del repo son de bash |
| [Docker](https://docs.docker.com/get-docker/) | MySQL, Metabase y Airbyte (este último vía `abctl`, con 8 GB de memoria y 4 CPU) |
| Cuenta de [MotherDuck](https://motherduck.com) y su token de acceso | Es el almacén de datos; el token va en `MOTHERDUCK_TOKEN` |
| [uv](https://docs.astral.sh/uv/) | Python y dependencias (la versión de Python la fija `.python-version`) |
| Token de Kaggle | Solo para descargar los CSV de origen |
| Node.js | Solo para la CLI `mb` de Metabase y las skills |

## Puesta en marcha

Sigue el orden: cada paso usa lo que dejó el anterior (por ejemplo, el flujo de Prefect necesita la conexión de Airbyte, que necesita el MySQL cargado).

1. **Instalar uv y dependencias de Python.** Desde la raíz del repo:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   uv sync
   ```

   `uv sync` lee `pyproject.toml` y `uv.lock`, usa la versión de `.python-version` y crea `.venv/`. No hace falta activarlo: se usa `uv run`. Para agregar una dependencia: `uv add paquete`.

2. **Instalar dbt 2.** Es un binario aparte, no un paquete de Python: ver [`dbt/README.md`](dbt/README.md#instalación).

3. **Variables de entorno.**

   ```bash
   cp .env.example .env
   # Editar .env con tus credenciales
   ```

   `.env.example` documenta cada variable (MotherDuck, Airbyte, MySQL, Kaggle). `.env` está ignorado por git; no subas credenciales. Al principio solo necesitas `MOTHERDUCK_TOKEN` y las contraseñas de MySQL; las de Airbyte las obtienes en el paso 5.

4. **MySQL de origen y datos** (Docker, descarga de Kaggle, carga): [`mysql/README.md`](mysql/README.md).
5. **Airbyte** (instalación, fuente, destino, conexión): [`airbyte/README.md`](airbyte/README.md). Al terminar tendrás las tablas crudas en MotherDuck, esquema `main`.
6. **dbt** (conexión, `dbt deps`, `dbt build`): [`dbt/README.md`](dbt/README.md). Crea `main_staging` y `main_marts`.
7. **Pipeline con Prefect**, que repite los pasos 5 y 6 cada día: [`prefect/README.md`](prefect/README.md).
8. **Metabase**, Node.js y la CLI `mb`: [`metabase/README.md`](metabase/README.md).
9. **Skills** para asistentes de código (opcional): [`skills/README.md`](skills/README.md).

## Qué cambió respecto al repo original

Este repo es un fork de [rparrapy/fpuna-maven](https://github.com/rparrapy/fpuna-maven). La rama `dbt-v2` lo adapta a **dbt 2** y suma herramientas nuevas. Cada punto es un commit:

1. **uv en lugar de venv + `requirements.txt`.** `pyproject.toml`, `uv.lock` y `.python-version`. Ya no se instalan `dbt-duckdb` ni `prefect-dbt`.
2. **dbt 2.** `accepted_values` pasa sus parámetros bajo `arguments:` y `package-lock.yml` queda en el formato de dbt 2.
3. **Base `db_fuzzy_factory`.** `profiles.yml` y `_sources.yml` apuntaban a `airbyte_curso`, que no existe en esta cuenta de MotherDuck.
4. **Prefect.** El flujo llama al binario `dbt` y usa `dbt build`. La autenticación con Airbyte usa Client-Id y Client-Secret (Airbyte instalado con `abctl`); si no están definidos, usa usuario y contraseña como antes.
5. **Skill `metabase-cli`.** Para manejar Metabase desde la terminal con un asistente de código.

El detalle de la migración está en [`dbt/README.md`](dbt/README.md#migración-a-dbt-2). Metabase, Node.js y las skills son agregados de este fork y no forman parte de la migración.

## Verificación: qué se probó y qué no

Probado:
- `dbt debug`, `dbt build` y `dbt parse` con dbt 2.0.13, en local y contra MotherDuck.
- El pipeline de punta a punta desde Prefect con datos del MySQL local: carga inicial de 1.735.068 filas (mismos conteos por tabla que antes) y después una sesión de prueba que llegó como `records_synced: 1` hasta `fct_channel_performance`. La fila se borró al terminar.
- El flujo de Prefect con dbt en fallo (un modelo roto hace fallar la corrida).
- La autenticación de Airbyte con Client-Id y Client-Secret.
- Dos corridas simultáneas: con `global_limit=1` ya no chocan en MotherDuck (`dbt1308`).
- El cargador de MySQL (`mysql/load_csv.py`) y el usuario `airbyte_readonly`.
- `dbt docs serve`: levanta y la página principal responde.
- El dashboard de Metabase (ID 2): sus 21 tarjetas corren contra MotherDuck sin error y tres cifras coinciden con la consulta directa (32.313 órdenes, USD 1.938.509,75 de ingresos brutos, 472.871 sesiones).
- Los filtros `fecha` y `canal`: las tarjetas cambian al filtrar y las cifras coinciden con consultas directas a MotherDuck (por ejemplo, `canal=gsearch` en 2014: 10.788 órdenes y USD 690.355,05). La tarjeta de ventas diarias devuelve 0 filas si eliges un año anterior, porque solo muestra los últimos 30 días del dataset.
- Un clon limpio de la rama: `uv sync`, `dbt deps`, `dbt debug`, `dbt parse` y el enlace de la skill.
- Desde ese clon, Prefect: servidor, `serve`, `deployment run` y el modo solo dbt, todos en `Completed`. Al levantar `serve` también corrió la ejecución programada de las 6:00 que estaba atrasada.
- Pasos con Docker desde cero (contenedores temporales): MySQL con descarga de Kaggle, carga de los CSV y usuario de solo lectura; y Metabase, que conserva sus datos en el volumen al recrear el contenedor.
- La skill: Claude Code la detecta con el enlace simbólico y no sin él.

No probado:
- Que la corrida programada arranque puntualmente a las 6:00 con `serve` ya levantado.
