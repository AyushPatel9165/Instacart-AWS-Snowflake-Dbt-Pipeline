select
  p.product_id, p.product_name, p.aisle, p.department,
  count(op.order_id) as total_times_ordered,
  count(distinct op.order_id) as total_orders,
  sum(op.reordered)::float / nullif(count(*), 0) as reorder_rate
from {{ ref('silver_products') }} p
left join {{ ref('silver_order_products') }} op
  on p.product_id = op.product_id
group by 1,2,3,4
