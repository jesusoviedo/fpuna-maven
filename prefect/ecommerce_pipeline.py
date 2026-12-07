"""
Pipeline ELT para Maven Fuzzy Factory
MySQL -> Airbyte -> MotherDuck -> dbt
"""

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
import httpx
from prefect import flow, task, get_run_logger

# Cargar variables de entorno
load_dotenv()

# Configuración
AIRBYTE_HOST = os.getenv("AIRBYTE_HOST", "localhost")
AIRBYTE_PORT = int(os.getenv("AIRBYTE_PORT", 8000))
AIRBYTE_CONNECTION_ID = os.getenv("AIRBYTE_CONNECTION_ID")
AIRBYTE_CLIENT_ID = os.getenv("AIRBYTE_CLIENT_ID")
AIRBYTE_CLIENT_SECRET = os.getenv("AIRBYTE_CLIENT_SECRET")
AIRBYTE_USERNAME = os.getenv("AIRBYTE_USERNAME", "airbyte")
AIRBYTE_PASSWORD = os.getenv("AIRBYTE_PASSWORD", "password")
DBT_PROJECT_DIR = Path(__file__).parent.parent / "dbt"
DBT_PROFILES_DIR = (
    DBT_PROJECT_DIR
    if (DBT_PROJECT_DIR / "profiles.yml").exists()
    else Path.home() / ".dbt"
)


class AirbyteTokenAuth(httpx.Auth):
    """Autenticación con Client-Id y Client-Secret (Airbyte instalado con abctl).

    Pide un token de acceso y lo manda como Bearer. El token vence a los pocos
    minutos y un sync puede durar más, así que ante un 401 pide uno nuevo y
    repite la llamada.
    """

    def __init__(self, base_url: str, client_id: str, client_secret: str):
        self.token_url = f"{base_url}/applications/token"
        self.client_id = client_id
        self.client_secret = client_secret
        self.token: Optional[str] = None

    def _refresh_token(self) -> None:
        response = httpx.post(
            self.token_url,
            json={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            },
            timeout=30,
        )
        response.raise_for_status()
        self.token = response.json()["access_token"]

    def auth_flow(self, request):
        if self.token is None:
            self._refresh_token()
        request.headers["Authorization"] = f"Bearer {self.token}"
        response = yield request
        if response.status_code == 401:
            self._refresh_token()
            request.headers["Authorization"] = f"Bearer {self.token}"
            yield request


def airbyte_auth(base_url: str):
    """Client-Id/Client-Secret si están definidos (abctl); si no, usuario y
    contraseña con autenticación básica (Airbyte viejo con docker compose)."""
    if AIRBYTE_CLIENT_ID and AIRBYTE_CLIENT_SECRET:
        return AirbyteTokenAuth(base_url, AIRBYTE_CLIENT_ID, AIRBYTE_CLIENT_SECRET)
    return (AIRBYTE_USERNAME, AIRBYTE_PASSWORD)


@task(name="Extract and Load with Airbyte", retries=2, retry_delay_seconds=60)
def extract_and_load():
    """Extrae datos de MySQL y carga en MotherDuck via Airbyte"""
    logger = get_run_logger()
    base_url = f"http://{AIRBYTE_HOST}:{AIRBYTE_PORT}/api/v1"

    logger.info(f"Iniciando sync de Airbyte para connection {AIRBYTE_CONNECTION_ID}")

    with httpx.Client(timeout=30, auth=airbyte_auth(base_url)) as client:
        response = client.post(
            f"{base_url}/connections/sync", json={"connectionId": AIRBYTE_CONNECTION_ID}
        )
        if response.status_code == 409:
            logger.warning("Ya hay un sync en curso, esperando que termine...")
            # Obtener el job activo
            jobs_response = client.post(
                f"{base_url}/jobs/list",
                json={
                    "configTypes": ["sync"],
                    "configId": AIRBYTE_CONNECTION_ID,
                    "pagination": {"pageSize": 1},
                },
            )
            jobs_response.raise_for_status()
            job_id = jobs_response.json()["jobs"][0]["job"]["id"]
            logger.info(f"Job activo encontrado: {job_id}")
        else:
            response.raise_for_status()
            response_data = response.json()
            logger.info(f"Sync response: {response_data}")
            job_id = response_data["job"]["id"]
            logger.info(f"Job {job_id} iniciado")

        # Esperar a que el job termine
        while True:
            status_response = client.post(f"{base_url}/jobs/get", json={"id": job_id})
            status_response.raise_for_status()
            job_data = status_response.json()
            status = job_data["job"]["status"]
            logger.info(f"Job {job_id} status: {status}")

            if status == "succeeded":
                attempts = job_data.get("attempts") or [{}]
                records_synced = attempts[-1].get("attempt", {}).get("recordsSynced", 0)
                logger.info(f"Sync completado exitosamente: {records_synced} filas nuevas")
                return {"job_id": job_id, "records_synced": records_synced}
            elif status in ("failed", "cancelled"):
                raise RuntimeError(f"Airbyte job {job_id} terminó con status: {status}")

            time.sleep(10)


def run_dbt(args: list[str]) -> str:
    """Ejecuta un comando de dbt 2 desde la carpeta del proyecto dbt.

    dbt 2 es un binario independiente (no una dependencia de Python), así que
    se llama como un comando más. El proceso hereda las variables de entorno,
    incluidas las que carga load_dotenv() (por ejemplo MOTHERDUCK_TOKEN y,
    si está definida, DBT_TARGET para elegir el target).
    """
    logger = get_run_logger()
    dbt_bin = shutil.which("dbt")
    if dbt_bin is None:
        raise RuntimeError(
            "No se encontró el comando `dbt`. Instala dbt 2: "
            "https://docs.getdbt.com/docs/local/install-dbt"
        )

    command = [dbt_bin, *args, "--profiles-dir", str(DBT_PROFILES_DIR)]
    logger.info(f"Ejecutando: dbt {' '.join(args)}")
    result = subprocess.run(command, cwd=DBT_PROJECT_DIR, capture_output=True, text=True)
    logger.info(result.stdout)
    if result.returncode != 0:
        logger.error(result.stderr)
        raise RuntimeError(f"Falló `dbt {' '.join(args)}` (código {result.returncode})")
    return result.stdout


@task(name="Transform with dbt")
def transform(select: Optional[str] = None, run_tests: bool = True):
    """Construye los modelos con dbt.

    Con run_tests=True usa `dbt build`, que construye y testea en orden: si un
    test falla, no se construye lo que depende de ese modelo. Con
    run_tests=False usa `dbt run`.
    """
    run_dbt(["deps"])
    command = ["build" if run_tests else "run"]
    if select:
        command += ["--select", select]
    return run_dbt(command)


@task(name="Test with dbt")
def test_data(select: Optional[str] = None):
    """Ejecuta solo los tests de dbt."""
    command = ["test"]
    if select:
        command += ["--select", select]
    return run_dbt(command)


@task(name="Generate dbt docs")
def generate_docs():
    """Genera la documentación de dbt."""
    return run_dbt(["docs", "generate"])


@flow(name="Ecommerce ELT Pipeline")
def ecommerce_pipeline(
    run_extract: bool = True,
    run_transform: bool = True,
    run_tests: bool = True,
    run_docs: bool = False,
    dbt_select: Optional[str] = None,
):
    """
    Pipeline completo de ELT para Maven Fuzzy Factory

    Args:
        run_extract: Si ejecutar extracción de Airbyte
        run_transform: Si ejecutar transformaciones dbt
        run_tests: Si ejecutar tests de dbt
        run_docs: Si generar documentación
        dbt_select: Selector de modelos dbt (ej: "staging", "marts")
    """
    logger = get_run_logger()
    logger.info("Iniciando pipeline ELT de Maven Fuzzy Factory")

    airbyte_job_id = None
    records_synced = 0

    # 1. Extract & Load
    if run_extract:
        sync = extract_and_load()
        airbyte_job_id = sync["job_id"]
        records_synced = sync["records_synced"]

    # 2. Transform (dbt build ya incluye los tests)
    if run_transform:
        transform(select=dbt_select, run_tests=run_tests)

    # 3. Solo tests, si no se construyó nada
    elif run_tests:
        test_data(select=dbt_select)

    # 4. Documentation
    if run_docs:
        generate_docs()

    logger.info("Pipeline completado exitosamente!")

    return {
        "airbyte_job_id": airbyte_job_id,
        "records_synced": records_synced,
        "status": "success",
    }


@flow(name="dbt Only Pipeline")
def dbt_only_pipeline(select: Optional[str] = None, run_tests: bool = True):
    """Pipeline que solo ejecuta dbt (sin Airbyte)"""
    transform(select=select, run_tests=run_tests)


if __name__ == "__main__":
    # Opción 1: Ejecutar una vez
    # ecommerce_pipeline()

    # Opción 2: Ejecutar solo dbt
    # dbt_only_pipeline()

    # Opción 3: Servir con schedule
    ecommerce_pipeline.serve(
        name="ecommerce-daily",
        cron="0 6 * * *",  # Diario a las 6am
        # Una sola corrida a la vez: dos `dbt build` simultáneos sobre MotherDuck
        # chocan (Catalog write-write conflict). Las demás esperan su turno.
        global_limit=1,
        parameters={
            "run_extract": True,
            "run_transform": True,
            "run_tests": True,
            "run_docs": False,
        },
    )
