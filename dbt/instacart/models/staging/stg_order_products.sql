select
  order_id, product_id,
  add_to_cart_order, reordered, ingest_date
from {{ source('bronze', 'ORDER_PRODUCTS') }}
where order_id is not null and product_id is not null
