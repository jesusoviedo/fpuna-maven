# Airbyte

Airbyte copia las 6 tablas del MySQL de origen a MotherDuck (base `db_fuzzy_factory`, esquema `main`). Se configura en su interfaz, así que esta carpeta solo tiene documentación.

## 1. Instalar con abctl

Requisitos: Docker en marcha, 8 GB de memoria y 4 CPU (con 2 CPU, usa el modo de pocos recursos).

> Esta sección sale de la [guía oficial](https://docs.airbyte.com/platform/using-airbyte/getting-started/oss-quickstart) y **no se probó desde cero** en este proyecto (Airbyte ya estaba instalado; `abctl` v0.30.4).

```bash
curl -LsfS https://get.airbyte.com | bash -        # instala abctl (Linux y macOS)
abctl local install                                # puede tardar hasta 30 minutos
# con menos de 4 CPU: abctl local install --low-resource-mode
```

La interfaz queda en http://localhost:8000.

```bash
abctl local credentials        # Email, Password, Client-Id y Client-Secret
```

Para desinstalar conservando los datos: `abctl local uninstall`.

**Recurso adicional:** [Instalar Airbyte en WSL](https://medium.com/@j92riquelme/instalar-airbyte-en-wsl-3f2f496188dc), post en Medium.

## 2. Fuente: MySQL

Antes, ten el MySQL cargado y el usuario `airbyte_readonly` ([`mysql/README.md`](../mysql/README.md)). En **Sources → MySQL**:

| Campo | Valor |
|-------|-------|
| Host | `172.17.0.1` (puerta de enlace de Docker; compruébala con `docker network inspect bridge`) |
| Puerto | `3306` |
| Base de datos | `mavenfuzzyfactory` |
| Usuario / contraseña | `airbyte_readonly` y la clave que elegiste |
| SSL | `required` |

Airbyte corre dentro de un clúster de Docker, por eso `localhost` no sirve: apuntaría al propio clúster. Una fuente temporal (por ejemplo, un túnel de ngrok) deja de funcionar cuando el túnel se cierra.

## 3. Destino: MotherDuck

En **Destinations → MotherDuck**: como API key, tu `MOTHERDUCK_TOKEN` (se escribe solo en la interfaz), y como ruta de destino `md:db_fuzzy_factory`.

## 4. Conexión

En **Connections → New connection**, con la fuente y el destino anteriores, selecciona las 6 tablas con **Incremental | Append + Deduped** y cursor `created_at`:

| Tabla | Clave primaria |
|-------|----------------|
| `website_sessions` | `website_session_id` |
| `website_pageviews` | `website_pageview_id` |
| `products` | `product_id` |
| `orders` | `order_id` |
| `order_items` | `order_item_id` |
| `order_item_refunds` | `order_item_refund_id` |

El UUID de la URL de la conexión (`.../connections/<id>/...`) es el `AIRBYTE_CONNECTION_ID` de `.env`. El resto de las variables `AIRBYTE_*` está en [`prefect/README.md`](../prefect/README.md#variables-de-entorno).

La primera carga son 1.735.068 filas. Después, cada sync agrega solo lo que tenga un `created_at` posterior al último copiado.

## Problemas conocidos

| Síntoma | Causa | Qué hacer |
|---------|-------|-----------|
| El sync termina en `succeeded` con 0 filas y sin estadísticas por tabla | La conexión no tiene tablas seleccionadas (pasa al cambiar la fuente) | Pestaña **Schema**: actualiza el esquema y selecciona las 6 tablas |
| Tras guardar el esquema, las tablas de MotherDuck quedan vacías un rato | Airbyte las limpia (job `reset_connection`) antes de recargar | No corras `dbt build` hasta que termine el sync siguiente |
| `Failed to download extension "motherduck"` | Fallo de red del conector de destino | Reintentar |
| 401 con usuario y contraseña en la API | Airbyte de `abctl` no acepta autenticación básica | Usar Client-Id y Client-Secret |
| 409 al lanzar un sync | Ya hay un job en curso | Esperar (el flujo de Prefect lo hace solo) |
