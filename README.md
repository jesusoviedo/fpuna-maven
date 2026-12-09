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
| Origen | MySQL | Sesiones web, pageviews, productos, órdenes, ítems y reembolsos | [`mysql/`](mysql/README.md) |
| Carga | Airbyte | Copia las tablas tal cual a MotherDuck (esquema `main`) | [`mysql/`](mysql/README.md#5-conectar-airbyte) y `AIRBYTE_*` en `.env` |
| Transformación | dbt 2 | Limpia (`main_staging`) y modela (`main_marts`) | [`dbt/`](dbt/README.md) |
| Almacén | MotherDuck | DuckDB en la nube; base `db_fuzzy_factory` | `MOTHERDUCK_TOKEN` en `.env` |
| Orquestación | Prefect | Corre Airbyte y después dbt, cada día a las 6:00 | [`prefect/`](prefect/README.md) |
| Consumo | Metabase | Dashboards sobre `main_marts` | http://localhost:3000 |

### Estructura del repositorio

```
.
├── dbt/                      # proyecto dbt 2          → dbt/README.md
├── prefect/                  # flujo Airbyte → dbt     → prefect/README.md
├── mysql/                    # MySQL de origen y carga → mysql/README.md
├── .agents/skills/           # skill metabase-cli (la leen Codex, Copilot, etc.)
├── .claude/skills/           # enlace a la skill para Claude Code
├── pyproject.toml, uv.lock   # dependencias de Python (uv)
└── .env.example              # variables de entorno (copiar a .env)
```

Cada carpeta principal tiene su propio README con el detalle:

| Carpeta | Qué encuentras |
|---------|----------------|
| [`dbt/`](dbt/README.md) | Instalación de dbt 2, conexión, comandos, migración, modelos y métricas |
| [`prefect/`](prefect/README.md) | Variables de Airbyte, cómo ejecutar el flujo y cómo funciona |
| [`mysql/`](mysql/README.md) | MySQL con Docker, datos de Kaggle, carga y conexión de Airbyte |

## Qué cambió respecto al repo original

Este repo es un fork de [rparrapy/fpuna-maven](https://github.com/rparrapy/fpuna-maven). La rama `dbt-v2` lo adapta a **dbt 2** y suma herramientas nuevas. Cada punto es un commit:

1. **uv en lugar de venv + `requirements.txt`.** `pyproject.toml`, `uv.lock` y `.python-version`. Ya no se instalan `dbt-duckdb` ni `prefect-dbt`.
2. **dbt 2.** `accepted_values` pasa sus parámetros bajo `arguments:` y `package-lock.yml` queda en el formato de dbt 2.
3. **Base `db_fuzzy_factory`.** `profiles.yml` y `_sources.yml` apuntaban a `airbyte_curso`, que no existe en esta cuenta de MotherDuck.
4. **Prefect.** El flujo llama al binario `dbt` y usa `dbt build`. La autenticación con Airbyte usa Client-Id y Client-Secret (Airbyte instalado con `abctl`); si no están definidos, usa usuario y contraseña como antes.
5. **Skill `metabase-cli`.** Para manejar Metabase desde la terminal con un asistente de código.

El detalle de la migración está en [`dbt/README.md`](dbt/README.md#migración-a-dbt-2). Metabase, Node.js y las skills son agregados de este fork y no forman parte de la migración.

## Setup

Orden recomendado (los pasos con carpeta propia remiten a su README):

1. **uv y dbt 2.**

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   dbt 2 es un binario aparte: ver [`dbt/README.md`](dbt/README.md#instalación).

2. **Dependencias de Python.** Desde la raíz del repo:

   ```bash
   uv sync
   ```

   uv lee `pyproject.toml` y `uv.lock`, usa la versión de `.python-version` y crea `.venv/`. No hace falta activarlo: se usa `uv run`. Para agregar una dependencia: `uv add paquete`.

3. **Variables de entorno.**

   ```bash
   cp .env.example .env
   # Editar .env con tus credenciales
   ```

   `.env.example` documenta cada variable (MotherDuck, Airbyte, MySQL, Kaggle). Está ignorado por git; no subas credenciales.

4. **MySQL de origen y datos:** [`mysql/README.md`](mysql/README.md).
5. **dbt** (conexión, `dbt deps`, `dbt build`): [`dbt/README.md`](dbt/README.md).
6. **Pipeline con Prefect** (incluye las credenciales de Airbyte): [`prefect/README.md`](prefect/README.md).
7. **Node.js**, solo para la CLI de Metabase y las skills (abajo).

### Instalar Node.js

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

`mb auth login` abre el navegador para iniciar sesión. Si no se abre (por ejemplo en WSL), o si el login termina pero `mb dashboard list` sigue diciendo "Not authenticated" (pasó tras reiniciar WSL), usa "With an API key": créala en **Admin → Configuración → Autenticación → API keys**, con el grupo Administradores. Un login hecho en otra terminal o entorno no se comparte: el perfil se guarda en `~/.config/metabase-cli/profiles.json`. Con `mb` se pueden crear y actualizar colecciones, tarjetas y dashboards desde la terminal (`mb --help`).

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
