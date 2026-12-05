select
  department,
  count(distinct p.product_id) as unique_products,
  count(op.order_id) as total_items_ordered,
  count(distinct op.order_id) as total_orders
from {{ ref('silver_products') }} p
left join {{ ref('silver_order_products') }} op
  on p.product_id = op.product_id
group by department
order by total_items_ordered desc
