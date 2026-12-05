select
  o.user_id,
  count(distinct o.order_id) as total_orders,
  count(op.product_id) as total_items,
  avg(o.days_since_prior_order) as avg_days_between_orders,
  sum(case when op.reordered = 1 then 1 else 0 end)::float
    / nullif(count(op.product_id), 0) as reorder_rate
from {{ ref('silver_orders') }} o
left join {{ ref('silver_order_products') }} op
  on o.order_id = op.order_id
group by o.user_id
