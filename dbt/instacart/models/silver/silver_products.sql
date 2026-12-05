select distinct
  product_id, product_name,
  aisle_id, aisle, department_id, department, ingest_date
from {{ ref('stg_products') }}
