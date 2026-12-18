# Metabase

Dashboards sobre las tablas de `main_marts` (las que crea dbt: ver [`dbt/README.md`](../dbt/README.md)). Se configura en Docker y en su interfaz, así que esta carpeta solo tiene documentación.

Orden: [Docker](#instalar-y-arrancar) → [dashboard](#el-dashboard) → [Node.js](#instalar-nodejs) → [CLI `mb`](#cli-de-metabase-mb) (opcional, para manejar Metabase desde la terminal).

## Instalar y arrancar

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

## El dashboard

"Maven Fuzzy Factory — Dashboard de Ecommerce", en la colección "Maven Fuzzy Factory". Tiene totales del periodo, comparación del último mes, tráfico y conversión, dispositivos, productos, reembolsos y ventas diarias.

| Filtro | Qué filtra |
|--------|------------|
| `fecha` | Fecha de la orden; en las tarjetas de tráfico, la de la sesión |
| `canal` | `utm_source` |

La tarjeta de ventas diarias muestra solo los últimos 30 días del dataset (hasta el 19/03/2015): con un año anterior queda vacía.

## Instalar Node.js

Hace falta para `mb` (la CLI de Metabase) y para `npx skills` (las [skills](../skills/README.md)). En [nodejs.org/es/download](https://nodejs.org/es/download) la versión recomendada es la LTS (al escribir esto, v26.14.0). Aquí se instala con [nvm](https://github.com/nvm-sh/nvm), que permite cambiar de versión sin permisos de administrador:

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

## CLI de Metabase (`mb`)

Requiere Node.js (sección anterior) y Metabase 58 o posterior.

```bash
npm install -g @metabase/cli
mb auth login --url http://localhost:3000
mb auth status
```

`mb auth login` abre el navegador para iniciar sesión. Si no se abre (por ejemplo en WSL), o si el login termina pero `mb dashboard list` sigue diciendo "Not authenticated" (pasó tras reiniciar WSL), usa "With an API key": créala en **Admin → Configuración → Autenticación → API keys**, con el grupo Administradores. Un login hecho en otra terminal o entorno no se comparte: el perfil se guarda en `~/.config/metabase-cli/profiles.json`. Con `mb` se pueden crear y actualizar colecciones, tarjetas y dashboards desde la terminal (`mb --help`).
