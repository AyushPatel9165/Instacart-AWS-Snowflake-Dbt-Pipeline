select
  product_id, product_name,
  aisle_id, aisle, department_id, department, ingest_date
from {{ source('bronze', 'PRODUCTS') }}
where product_id is not null
