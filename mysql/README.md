# MySQL de origen

La fuente de Airbyte es un MySQL con los datos de la tienda. Aquí se levanta uno propio con Docker y se carga con el dataset de Maven Fuzzy Factory de Kaggle.

| Archivo | Qué es |
|---------|--------|
| [`schema.sql`](schema.sql) | `CREATE TABLE IF NOT EXISTS` de las 6 tablas |
| [`load_csv.py`](load_csv.py) | Cargador de los CSV (usa `LOAD DATA` dentro del contenedor) |
| `data/` | CSV y notebook descargados (ignorada por git) |

Variables (plantilla en [`.env.example`](../.env.example)): `MYSQL_ROOT_PASSWORD`, `MYSQL_AIRBYTE_PASSWORD` y, opcionales, `MYSQL_CONTAINER`, `MYSQL_DATABASE`, `KAGGLE_API_TOKEN`.

## 1. Levantar MySQL

Elige tus propias contraseñas (no las subas al repo):

```bash
export MYSQL_ROOT_PASSWORD='cambia-esta-clave-root'

docker run -d --name mysql-maven --restart unless-stopped \
  -p 3306:3306 -v mysql_data:/var/lib/mysql \
  -e MYSQL_DATABASE=mavenfuzzyfactory \
  -e MYSQL_ROOT_PASSWORD="$MYSQL_ROOT_PASSWORD" \
  -e MYSQL_USER=user_fuzzy_factory -e MYSQL_PASSWORD='cambia-esta-clave-usuario' \
  mysql:8.4
```

- `-v mysql_data:...` guarda los datos en un volumen: sobreviven si borras el contenedor.
- `--restart unless-stopped` lo levanta solo cuando se reinicia Docker.
- La primera vez MySQL se inicializa y **se reinicia una vez**; tarda un par de minutos. Está listo cuando `docker logs mysql-maven` muestra `ready for connections` con `port: 3306`.

## 2. Descargar los datos de Kaggle

El [notebook](https://www.kaggle.com/code/rubenman/maven-fuzzy-factory) usa el dataset [`rubenman/maven-fuzzy-factory-dataset`](https://www.kaggle.com/datasets/rubenman/maven-fuzzy-factory-dataset). Se baja con la CLI de Kaggle.

1. **Token.** En Kaggle, *Settings → API*, crea un token. La CLI lo busca en `KAGGLE_API_TOKEN` o en `~/.kaggle/access_token`:

   ```bash
   export KAGGLE_API_TOKEN='tu-token'      # opción 1: variable de entorno
   # opción 2: archivo solo legible por ti
   mkdir -p ~/.kaggle && printf '%s' 'tu-token' > ~/.kaggle/access_token && chmod 600 ~/.kaggle/access_token
   ```

   El token es una credencial: no lo subas al repo ni lo pegues en chats.

2. **Instalar la CLI**, con uv (sin `sudo`):

   ```bash
   uv tool install --python 3.12 --with six kaggle
   kaggle --version
   ```

   Se fija Python 3.12 y se agrega `six` porque con Python 3.14 y sin `six` falla con `ModuleNotFoundError: No module named 'six'` (CLI 2.2.5). Si `kaggle` no se encuentra, agrega `~/.local/bin` al `PATH`.

3. **Bajar notebook y datos** a `mysql/data/`:

   ```bash
   mkdir -p mysql/data && cd mysql/data
   kaggle kernels pull rubenman/maven-fuzzy-factory -m      # notebook y metadata
   kaggle datasets download rubenman/maven-fuzzy-factory-dataset --unzip
   cd ../..
   ```

   `kernels pull` baja solo el código y un `kernel-metadata.json`; ahí `dataset_sources` indica el dataset con los CSV (15,7 MB comprimido). Para verlos antes: `kaggle datasets files rubenman/maven-fuzzy-factory-dataset`. Revisa la licencia del dataset antes de reutilizarlo.

Quedan seis CSV, uno por tabla:

```
mysql/data/
├── website_sessions.csv      472.871 filas
├── website_pageviews.csv   1.188.124 filas
├── products.csv                    4 filas
├── orders.csv                 32.313 filas
├── order_items.csv            40.025 filas
└── order_item_refunds.csv      1.731 filas
```

## 3. Cargar

Desde la raíz del repo:

```bash
uv run mysql/load_csv.py mysql/data
```

El cargador lee `MYSQL_ROOT_PASSWORD` de `.env` (o de la terminal, que tiene prioridad). Sin `.env`: `MYSQL_ROOT_PASSWORD=... uv run mysql/load_csv.py mysql/data`.

Crea las tablas con `schema.sql` y carga cada CSV con `LOAD DATA`. Lee los nombres de columna de la primera fila, así que el orden no importa, y convierte vacío y `NULL` en `NULL`. Avisa si falta un CSV y rechaza columnas que la tabla no tenga. Tarda varios minutos (`website_pageviews` supera el millón de filas). Se puede repetir: vacía cada tabla antes de cargarla. Por defecto usa el contenedor `mysql-maven` y la base `mavenfuzzyfactory`.

Para comprobar:

```bash
docker exec -e MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql-maven mysql -uroot mavenfuzzyfactory \
  -e "select count(*) as ordenes, sum(price_usd) as ingresos from orders"
```

Con los datos originales: 32.313 órdenes y USD 1.938.509,75 de ingresos.

## 4. Usuario de solo lectura para Airbyte

Airbyte solo necesita `SELECT`:

```bash
docker exec -e MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql-maven mysql -uroot -e "
  CREATE USER 'airbyte_readonly'@'%' IDENTIFIED BY 'cambia-esta-clave-airbyte';
  GRANT SELECT ON mavenfuzzyfactory.* TO 'airbyte_readonly'@'%';"
```

## 5. Conectar Airbyte

En la interfaz de Airbyte (**Sources → MySQL**):

| Campo | Valor |
|-------|-------|
| Host | `172.17.0.1` (puerta de enlace de Docker; compruébala con `docker network inspect bridge`) |
| Puerto | `3306` |
| Base de datos | `mavenfuzzyfactory` |
| Usuario / contraseña | `airbyte_readonly` y la clave que elegiste |
| SSL | `required` |

Airbyte (`abctl`) corre dentro de un clúster de Docker, por eso `localhost` no sirve: apuntaría al propio clúster. Una fuente temporal (por ejemplo, un túnel de ngrok) deja de funcionar cuando el túnel se cierra. Guardada la fuente, la prueba de conexión debe dar éxito. El destino es MotherDuck (`db_fuzzy_factory`) y la conexión es incremental con deduplicación (`append_dedup`).

**Si cambias la fuente de una conexión que ya existía**, revisa la pestaña **Schema** de la conexión: actualiza el esquema de la fuente y vuelve a seleccionar las 6 tablas. Si no queda ninguna seleccionada, el sync termina en `succeeded` pero no copia nada (0 filas, sin estadísticas por stream). Al guardar el cambio, Airbyte puede limpiar primero las tablas de destino (job `reset_connection`): no corras `dbt build` hasta que termine el sync siguiente.

Las credenciales para el flujo de Prefect están en [`prefect/README.md`](../prefect/README.md).
