#!/usr/bin/env python3
"""Carga los CSV del dataset en el MySQL del contenedor Docker.

Uso (desde la raíz del repo):
    uv run mysql/load_csv.py <carpeta con los CSV>      (con MYSQL_ROOT_PASSWORD en .env)
    MYSQL_ROOT_PASSWORD=... uv run mysql/load_csv.py <carpeta con los CSV>

Espera un archivo por tabla, con el nombre de la tabla: website_sessions.csv,
website_pageviews.csv, products.csv, orders.csv, order_items.csv y
order_item_refunds.csv. Las columnas se toman de la primera fila de cada CSV,
así que no importa su orden. Vacío y NULL se cargan como NULL.

Variables (todas opcionales salvo la contraseña):
    MYSQL_ROOT_PASSWORD  contraseña de root del contenedor (obligatoria; puede ir en .env)
    MYSQL_CONTAINER      nombre del contenedor        (mysql-maven)
    MYSQL_DATABASE       base de datos                (mavenfuzzyfactory)
"""

import csv
import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

# Lee el .env de la raíz del repo; una variable ya definida en la terminal tiene prioridad.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

CONTAINER = os.getenv("MYSQL_CONTAINER", "mysql-maven")
DATABASE = os.getenv("MYSQL_DATABASE", "mavenfuzzyfactory")
PASSWORD = os.getenv("MYSQL_ROOT_PASSWORD")
SCHEMA = Path(__file__).with_name("schema.sql")
# El orden importa solo por claridad: no hay claves foráneas.
TABLES = [
    "products",
    "website_sessions",
    "website_pageviews",
    "orders",
    "order_items",
    "order_item_refunds",
]
INFILE_DIR = "/var/lib/mysql-files"  # única carpeta que MySQL deja leer por defecto


def mysql(sql: str | None = None, stdin: bytes | None = None) -> str:
    cmd = ["docker", "exec", "-i", "-e", f"MYSQL_PWD={PASSWORD}", CONTAINER,
           "mysql", "-uroot", DATABASE, "--batch", "--skip-column-names"]
    if sql is not None:
        cmd += ["-e", sql]
    result = subprocess.run(cmd, input=stdin, capture_output=True)
    if result.returncode != 0:
        sys.exit(f"Error de MySQL: {result.stderr.decode().strip()}")
    return result.stdout.decode().strip()


def wait_for_mysql(timeout: int = 180) -> None:
    """MySQL se reinicia una vez al terminar su primera inicialización.

    El servidor temporal de ese arranque no acepta conexiones TCP, así que se
    espera a una por TCP para estar seguros de que ya es el definitivo.
    """
    cmd = ["docker", "exec", "-e", f"MYSQL_PWD={PASSWORD}", CONTAINER,
           "mysqladmin", "-uroot", "-h127.0.0.1", "ping"]
    deadline = time.time() + timeout
    while time.time() < deadline:
        if subprocess.run(cmd, capture_output=True).returncode == 0:
            return
        time.sleep(3)
    sys.exit(f"MySQL no respondió en {timeout} s. Revisa: docker logs {CONTAINER}")


def header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [c.strip() for c in next(csv.reader(f))]


def table_columns(table: str) -> set[str]:
    out = mysql(
        "select column_name from information_schema.columns "
        f"where table_schema='{DATABASE}' and table_name='{table}'"
    )
    return set(out.split())


def main() -> None:
    if not PASSWORD:
        sys.exit("Define MYSQL_ROOT_PASSWORD con la contraseña de root del contenedor.")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    missing = [t for t in TABLES if not (folder / f"{t}.csv").exists()]
    if missing:
        found = sorted(p.name for p in folder.glob("*.csv"))
        sys.exit(f"Faltan estos CSV en {folder}: {', '.join(m + '.csv' for m in missing)}\nHay: {found}")

    wait_for_mysql()
    mysql(stdin=SCHEMA.read_bytes())
    print(f"Esquema creado en {CONTAINER}/{DATABASE}")

    for table in TABLES:
        path = folder / f"{table}.csv"
        cols = header(path)
        unknown = set(cols) - table_columns(table)
        if unknown:
            sys.exit(f"{path.name}: columnas que la tabla no tiene: {sorted(unknown)}")
        mysql(f"truncate table {table}")
        target = f"{INFILE_DIR}/{table}.csv"
        subprocess.run(["docker", "cp", str(path), f"{CONTAINER}:{target}"], check=True)
        variables = ", ".join(f"@v{i}" for i in range(len(cols)))
        sets = ", ".join(
            f"`{c}` = NULLIF(NULLIF(TRIM(REPLACE(@v{i}, CHAR(13), '')), ''), 'NULL')" for i, c in enumerate(cols)
        )
        mysql(
            f"load data infile '{target}' into table {table} "
            "character set utf8mb4 fields terminated by ',' optionally enclosed by '\"' "
            f"lines terminated by '\\n' ignore 1 lines ({variables}) set {sets}"
        )
        subprocess.run(["docker", "exec", CONTAINER, "rm", "-f", target], check=True)
        print(f"  {table}: {mysql(f'select count(*) from {table}')} filas")


if __name__ == "__main__":
    main()
