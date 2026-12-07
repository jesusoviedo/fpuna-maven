# Maven Fuzzy Factory ELT Pipeline

Pipeline de datos para el ecommerce Maven Fuzzy Factory.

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
| Origen | MySQL | Sesiones web, pageviews, productos, órdenes, ítems y reembolsos | Servidor de la tienda |
| Carga | Airbyte | Copia las tablas tal cual a MotherDuck (esquema `main`) | `AIRBYTE_*` en `.env` |
| Transformación | dbt 2 | Limpia (`main_staging`) y modela (`main_marts`) | [`dbt/`](dbt/) |
| Almacén | MotherDuck | DuckDB en la nube; base `db_fuzzy_factory` | `MOTHERDUCK_TOKEN` en `.env` |
| Orquestación | Prefect | Corre Airbyte y después dbt, cada día a las 6:00 | [`prefect/ecommerce_pipeline.py`](prefect/ecommerce_pipeline.py) |
| Consumo | Metabase | Dashboards sobre `main_marts` | http://localhost:3000 |

### Estructura del repositorio

```
.
├── dbt/                      # proyecto dbt 2
│   ├── models/staging/       #   limpieza de los datos crudos (vistas)
│   ├── models/marts/         #   tablas para el negocio
│   ├── tests/                #   tests singulares
│   └── profiles.yml          #   conexión a MotherDuck
├── prefect/
│   └── ecommerce_pipeline.py # flujo: Airbyte → dbt build
├── .agents/skills/           # skill metabase-cli (la leen Codex, Copilot, etc.)
├── .claude/skills/           # enlace a la skill para Claude Code
├── pyproject.toml, uv.lock   # dependencias de Python (uv)
└── .env.example              # variables de entorno (copiar a .env)
```

## Qué cambió respecto al repo original

Este repo es un fork de [rparrapy/fpuna-maven](https://github.com/rparrapy/fpuna-maven). La rama `dbt-v2` lo adapta a **dbt 2** y suma herramientas nuevas. Cada punto es un commit:

1. **uv en lugar de venv + `requirements.txt`.** `pyproject.toml`, `uv.lock` y `.python-version`. Ya no se instalan `dbt-duckdb` ni `prefect-dbt`.
2. **dbt 2.** `accepted_values` pasa sus parámetros bajo `arguments:` y `package-lock.yml` queda en el formato de dbt 2.
3. **Base `db_fuzzy_factory`.** `profiles.yml` y `_sources.yml` apuntaban a `airbyte_curso`, que no existe en esta cuenta de MotherDuck.
4. **Prefect.** El flujo llama al binario `dbt` y usa `dbt build`. La autenticación con Airbyte usa Client-Id y Client-Secret (Airbyte instalado con `abctl`); si no están definidos, usa usuario y contraseña como antes.
5. **Skill `metabase-cli`.** Para manejar Metabase desde la terminal con un asistente de código.

Las secciones siguientes explican cómo usar cada parte. Metabase, Node.js y las skills son agregados de este fork y no forman parte de la migración a dbt 2.

## Migración a dbt 2

dbt 2 es un binario único (motor en Rust), no un paquete de Python. Por eso el entorno de uv no incluye ningún paquete de dbt: así hay un solo comando `dbt` y no puede taparlo una versión 1.x del entorno virtual.

Cambios que exigió este proyecto:

| Error | Causa | Arreglo |
|-------|-------|---------|
| `dbt1159` | Parámetros de un test fuera de `arguments:` | Mover `values` bajo `arguments:` en `_stg__models.yml` |
| `dbt1308` | La base `airbyte_curso` no existe | Usar `db_fuzzy_factory` en `profiles.yml` y `_sources.yml` |

Para revisar un proyecto propio antes de migrarlo: `dbt parse --show-all-deprecations`. Para corregir lo automático: `uvx dbt-autofix deprecations --dry-run` (si falla con Python 3.14, usa `uvx --python 3.12 dbt-autofix ...`).

En el flujo de Prefect se usa `dbt build` en vez de `dbt run` más `dbt test`: construye y testea en orden, y si un test falla no se construye lo que depende de ese modelo.

## Setup

El proyecto usa [uv](https://docs.astral.sh/uv/) para Python (Prefect y sus dependencias) y **dbt 2**, que es un binario aparte y no se instala con uv.

### 1. Instalar uv y dbt 2

```bash
# uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# dbt 2 (Linux, macOS o WSL; otras opciones en https://docs.getdbt.com/docs/local/install-dbt)
curl -fsSL https://public.cdn.getdbt.com/fs/install/install.sh | sh -s -- --update
dbt --version
```

### 2. Instalar las dependencias de Python

Desde la raíz del repo:

```bash
uv sync
```

uv lee `pyproject.toml` y `uv.lock`, usa la versión de Python de `.python-version` y crea el entorno en `.venv/`. No hace falta activarlo: los comandos se ejecutan con `uv run`.

Para agregar una dependencia: `uv add nombre-del-paquete`.

### 3. Configurar variables de entorno

```bash
cp .env.example .env
# Editar .env con tus credenciales
```

Variables de Airbyte:

- `AIRBYTE_CONNECTION_ID`: el UUID que aparece en la URL de la conexión en la interfaz de Airbyte (`.../connections/<id>/...`).
- Airbyte instalado con `abctl`: `AIRBYTE_CLIENT_ID` y `AIRBYTE_CLIENT_SECRET`, con el Client-Id y el Client-Secret que muestra `abctl local credentials`.
- Airbyte viejo con `docker compose`: deja vacíos los dos anteriores; el flujo usa `AIRBYTE_USERNAME` y `AIRBYTE_PASSWORD`.

El flujo de Prefect carga `.env` solo. Para usar dbt a mano, la variable `MOTHERDUCK_TOKEN` tiene que estar en tu terminal:

```bash
set -a && source .env && set +a
```

### 4. Verificar la conexión de dbt

La conexión está en `dbt/profiles.yml` y lee el token con `env_var('MOTHERDUCK_TOKEN')`. Ejecuta dbt desde la carpeta `dbt/` para que use ese archivo:

```bash
cd dbt
dbt debug
```

### 5. Instalar paquetes dbt

```bash
dbt deps
```

### 6. Instalar Node.js (solo para la CLI de Metabase y las skills)

Hace falta para `mb` (la CLI de Metabase) y para `npx skills`. En [nodejs.org/es/download](https://nodejs.org/es/download) la versión recomendada es la LTS (al escribir esto, v26.14.0). Aquí se instala con [nvm](https://github.com/nvm-sh/nvm), que permite cambiar de versión sin permisos de administrador:

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.41.0/install.sh | bash
source ~/.bashrc          # o abre una terminal nueva
nvm install --lts
node -v
npm -v
which npm                 # debe estar en ~/.nvm/, no en /mnt/c/ (WSL)
```

Si `node -v` falla con `libatomic.so.1: cannot open shared object file` (Ubuntu o WSL), falta una librería del sistema, no Node:

```bash
sudo apt update && sudo apt install -y libatomic1
```

En WSL, el `npm` de Windows puede aparecer antes en el `PATH`. Si `which npm` muestra `/mnt/c/...`, instala Node con nvm como arriba para que `npm` y `node` sean los de Linux.

### 7. Airbyte

Las credenciales de un Airbyte instalado con `abctl` se ven con `abctl local credentials`. Para el flujo de Prefect sirven el **Client-Id** y el **Client-Secret** (variables `AIRBYTE_CLIENT_ID` y `AIRBYTE_CLIENT_SECRET` del paso 3). El flujo pide un token a Airbyte, que dura 15 minutos, y lo renueva solo si vence durante un sync largo.

El usuario y la contraseña no sirven con este Airbyte: rechaza la autenticación básica (error 401).

## Uso

### Ejecutar dbt manualmente

```bash
cd dbt

# Construir y testear todo, en orden
dbt build

# Solo staging, o solo marts
dbt build --select staging
dbt build --select marts

# Solo los tests
dbt test

# Generar documentación
dbt docs generate
dbt docs serve
```

### Ejecutar el pipeline con Prefect

**Terminal 1**, servidor de Prefect (interfaz en http://127.0.0.1:4200):

```bash
uv run prefect server start
```

**Terminal 2**, desde la raíz del repo:

```bash
uv run prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api
uv run python prefect/ecommerce_pipeline.py
```

El script registra el deployment `ecommerce-daily`, programado diariamente a las 6am, y queda esperando. Deja el proceso abierto.

Para ejecutarlo ahora, sin esperar al horario, usa el botón **Run** en la interfaz o:

```bash
uv run prefect deployment run "Ecommerce ELT Pipeline/ecommerce-daily"
```

Para correr solo dbt, sin Airbyte:

```bash
cd prefect
uv run python -c "from ecommerce_pipeline import dbt_only_pipeline; dbt_only_pipeline()"
```

El flujo llama al binario de dbt 2 con `dbt build`, que construye y testea en orden. Para usar otro target de `profiles.yml`, define `DBT_TARGET` en `.env`.

## Metabase

Metabase corre en Docker con la imagen [`ghcr.io/motherduckdb/metabase-duckdb`](https://github.com/motherduckdb/metabase_duckdb_driver), que trae el driver de DuckDB y MotherDuck.

```bash
docker run -d --name metabase_duckdb -p 3000:3000 \
  -v metabase-data:/home/metabase/data \
  -e MB_DB_FILE=/home/metabase/data/metabase.db \
  ghcr.io/motherduckdb/metabase-duckdb:latest
```

La interfaz queda en http://localhost:3000 (el primer arranque tarda un par de minutos). La primera vez te pide crear el usuario administrador. Si reinicias la máquina: `docker start metabase_duckdb`.

> **Datos de Metabase.** Metabase guarda usuarios, tarjetas y dashboards en un archivo (`MB_DB_FILE`). Con el volumen y la variable de arriba ese archivo queda en `metabase-data` y sobrevive aunque borres el contenedor. El volumen se monta en `/home/metabase/data` y no en una carpeta nueva porque la imagen corre con el usuario `metabase` y un volumen montado en una ruta inexistente pertenece a `root`: Metabase no puede escribir ahí y se apaga con `AccessDeniedException`. Sin `MB_DB_FILE`, los datos quedan dentro del contenedor y se pierden si lo borras. El dashboard **no está versionado en este repo**: vive solo en esos datos.
>
> Para sacar una copia de un contenedor que ya existe, con Metabase detenido: `docker cp metabase_duckdb:/home/metabase/metabase.db.mv.db ./respaldo-metabase.mv.db`

Para conectar los datos: **Admin → Bases de datos → Agregar base de datos → DuckDB**, con:

- **Database file:** `md:db_fuzzy_factory`
- **MotherDuck token:** el mismo `MOTHERDUCK_TOKEN` (se escribe solo en la interfaz de Metabase, nunca en archivos del repo).

Los dashboards usan las tablas del esquema `main_marts`: `obt_orders_enriched`, `fct_channel_performance` y `fct_daily_sales`.

### CLI de Metabase (`mb`)

Requiere Node.js (paso 6) y Metabase 58 o posterior.

```bash
npm install -g @metabase/cli
mb auth login --url http://localhost:3000
mb auth status
```

`mb auth login` abre el navegador para iniciar sesión. Si no se abre (por ejemplo en WSL), elige "With an API key" y usa una key creada en Metabase. Con `mb` se pueden crear y actualizar colecciones, tarjetas y dashboards desde la terminal (`mb --help`).

## Skills para asistentes de código

Una *skill* es una carpeta con un `SKILL.md` que le enseña a un asistente (Claude Code, Codex, Copilot, etc.) cómo hacer una tarea. Este repo incluye `metabase-cli`, que explica cómo manejar Metabase con `mb`:

```bash
npx skills add metabase/agent-skills --skill metabase-cli
```

Eso la instala en `.agents/skills/metabase-cli/` y registra la versión en `skills-lock.json`.

**Claude Code no lee `.agents/skills/`**, solo `.claude/skills/` (comprobado con la versión 2.1.325). Por eso el repo incluye un enlace simbólico:

```bash
mkdir -p .claude/skills
ln -s ../../.agents/skills/metabase-cli .claude/skills/metabase-cli
```

Abre una sesión nueva de Claude Code y escribe `/metabase-cli`. Otros agentes leen `.agents/skills/` directamente.

La skill es solo un punto de entrada: las instrucciones completas las trae la propia CLI con `mb skills get core`.

## Qué se probó y qué no

Probado:
- `dbt debug`, `dbt build` y `dbt parse` con dbt 2.0.13, en local y contra MotherDuck.
- El flujo de Prefect con dbt (éxito y fallo), y la autenticación de Airbyte con consultas de lectura (estado de jobs).
- La skill: Claude Code la detecta con el enlace simbólico y no sin él.

No probado:
- Un sync completo de Airbyte lanzado desde Prefect.
- El pipeline completo de punta a punta.
- `dbt docs serve`.

## Modelos dbt

### Staging (views)

| Modelo | Descripción |
|--------|-------------|
| `stg_sessions` | Sesiones web limpias (~450K registros) |
| `stg_pageviews` | Pageviews (~1.1M registros) |
| `stg_orders` | Órdenes con margen calculado (~32K registros) |
| `stg_order_items` | Items con nombre de producto (~54K registros) |
| `stg_refunds` | Reembolsos (~800 registros) |

### Marts (tables)

| Modelo | Descripción |
|--------|-------------|
| `fct_daily_sales` | Métricas diarias (sessions, orders, revenue, conversion) |
| `fct_channel_performance` | Performance por canal/campaña |
| `fct_product_performance` | Performance por producto |
| `obt_orders_enriched` | One Big Table con todo el contexto de cada orden |

## Métricas de Negocio

- **Conversion Rate**: `orders / sessions * 100`
- **Margin**: `price_usd - cogs_usd`
- **AOV (Average Order Value)**: `revenue / orders`
- **Revenue per Session**: `revenue / sessions`
- **Refund Rate**: `refunds / units_sold * 100`
