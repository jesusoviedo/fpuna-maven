# Orquestación con Prefect

[`ecommerce_pipeline.py`](ecommerce_pipeline.py) corre el pipeline: primero un sync de Airbyte y después `dbt build`.

| Flujo | Qué hace |
|-------|----------|
| `ecommerce_pipeline` | Airbyte → `dbt build` (opcional: tests y docs). Deployment `ecommerce-daily`, cada día a las 6:00 |
| `dbt_only_pipeline` | Solo dbt, sin Airbyte |

Parámetros de `ecommerce_pipeline`: `run_extract`, `run_transform`, `run_tests`, `run_docs`, `dbt_select`. El flujo devuelve `airbyte_job_id`, `records_synced` y `status`.

## Requisitos

Desde la raíz del repo: `uv sync`, `dbt` 2 instalado y `.env` completo (ver [README principal](../README.md#setup)). El flujo carga `.env` solo.

## Variables de entorno

Cómo instalar Airbyte, crear la conexión y obtener sus credenciales: [`airbyte/README.md`](../airbyte/README.md).

| Variable | Para qué |
|----------|----------|
| `AIRBYTE_CONNECTION_ID` | UUID de la URL de la conexión en Airbyte (`.../connections/<id>/...`) |
| `AIRBYTE_HOST`, `AIRBYTE_PORT` | Dónde corre Airbyte (por defecto `localhost:8000`) |
| `AIRBYTE_CLIENT_ID`, `AIRBYTE_CLIENT_SECRET` | Airbyte instalado con `abctl`: salen de `abctl local credentials` |
| `AIRBYTE_USERNAME`, `AIRBYTE_PASSWORD` | Airbyte viejo con `docker compose`; se usan si no hay Client-Id/Secret |
| `MOTHERDUCK_TOKEN` | Lo lee dbt (`profiles.yml`) |
| `DBT_TARGET` | Opcional: otro target de `profiles.yml` |

Con `abctl` el flujo pide un token a Airbyte (dura 15 minutos) y lo renueva solo si vence durante un sync largo. El usuario y la contraseña no sirven ahí: Airbyte rechaza la autenticación básica (401).

## Ejecutar

**Terminal 1**, servidor de Prefect (interfaz en http://127.0.0.1:4200):

```bash
uv run prefect server start
```

**Terminal 2**, desde la raíz del repo:

```bash
uv run prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api
uv run python prefect/ecommerce_pipeline.py
```

El script registra el deployment `ecommerce-daily` y queda esperando; deja el proceso abierto. Para correrlo ahora, usa el botón **Run** o:

```bash
uv run prefect deployment run "Ecommerce ELT Pipeline/ecommerce-daily"
```

Solo dbt, sin Airbyte:

```bash
cd prefect
uv run python -c "from ecommerce_pipeline import dbt_only_pipeline; dbt_only_pipeline()"
```

## Cómo funciona

- **dbt 2** es un binario: el flujo lo llama con `subprocess` y `dbt build`, que construye y testea en orden (si un test falla, no se construye lo que depende de él).
- **Una corrida a la vez** (`global_limit=1`): dos `dbt build` simultáneos sobre MotherDuck chocan con `Catalog write-write conflict` (`dbt1308`). Las demás esperan su turno.
- **Sync en curso:** si Airbyte responde 409, el flujo espera al job activo en vez de fallar.
- El task de Airbyte reintenta 2 veces, con 60 s entre intentos.
