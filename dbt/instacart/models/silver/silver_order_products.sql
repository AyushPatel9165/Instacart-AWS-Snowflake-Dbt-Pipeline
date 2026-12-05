select distinct
  order_id, product_id,
  add_to_cart_order, reordered, ingest_date
from {{ ref('stg_order_products') }}
