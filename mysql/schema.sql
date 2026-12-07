-- Esquema de la base de origen (MySQL) de Maven Fuzzy Factory.
-- Las columnas coinciden con las tablas que Airbyte copia a MotherDuck (esquema main).

CREATE TABLE IF NOT EXISTS website_sessions (
  website_session_id BIGINT       NOT NULL,
  created_at         DATETIME     NOT NULL,
  user_id            BIGINT       NOT NULL,
  is_repeat_session  TINYINT      NOT NULL,
  utm_source         VARCHAR(50)  NULL,
  utm_campaign       VARCHAR(50)  NULL,
  utm_content        VARCHAR(50)  NULL,
  device_type        VARCHAR(20)  NULL,
  http_referer       VARCHAR(255) NULL,
  PRIMARY KEY (website_session_id),
  KEY idx_sessions_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS website_pageviews (
  website_pageview_id BIGINT       NOT NULL,
  created_at          DATETIME     NOT NULL,
  website_session_id  BIGINT       NOT NULL,
  pageview_url        VARCHAR(255) NOT NULL,
  PRIMARY KEY (website_pageview_id),
  KEY idx_pageviews_created_at (created_at),
  KEY idx_pageviews_session (website_session_id)
);

CREATE TABLE IF NOT EXISTS products (
  product_id   BIGINT       NOT NULL,
  created_at   DATETIME     NOT NULL,
  product_name VARCHAR(100) NOT NULL,
  PRIMARY KEY (product_id)
);

CREATE TABLE IF NOT EXISTS orders (
  order_id           BIGINT        NOT NULL,
  created_at         DATETIME      NOT NULL,
  website_session_id BIGINT        NOT NULL,
  user_id            BIGINT        NOT NULL,
  primary_product_id BIGINT        NOT NULL,
  items_purchased    INT           NOT NULL,
  price_usd          DECIMAL(10,2) NOT NULL,
  cogs_usd           DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (order_id),
  KEY idx_orders_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS order_items (
  order_item_id   BIGINT        NOT NULL,
  created_at      DATETIME      NOT NULL,
  order_id        BIGINT        NOT NULL,
  product_id      BIGINT        NOT NULL,
  is_primary_item TINYINT       NOT NULL,
  price_usd       DECIMAL(10,2) NOT NULL,
  cogs_usd        DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (order_item_id),
  KEY idx_order_items_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS order_item_refunds (
  order_item_refund_id BIGINT        NOT NULL,
  created_at           DATETIME      NOT NULL,
  order_item_id        BIGINT        NOT NULL,
  order_id             BIGINT        NOT NULL,
  refund_amount_usd    DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (order_item_refund_id),
  KEY idx_refunds_created_at (created_at)
);
