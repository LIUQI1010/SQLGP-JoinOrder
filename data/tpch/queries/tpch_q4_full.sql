-- TPC-H query 4: join over all 8 TPC-H tables
-- customer - orders - lineitem - part - supplier - partsupp - nation - region

SELECT 
    c.c_name,
    s.s_name,
    p.p_name,
    n1.n_name as customer_nation,
    n2.n_name as supplier_nation,
    r1.r_name as customer_region,
    r2.r_name as supplier_region,
    COUNT(*) as order_count,
    SUM(l.l_quantity) as total_quantity,
    SUM(l.l_extendedprice * (1 - l.l_discount)) as total_revenue,
    AVG(ps.ps_supplycost) as avg_supply_cost
FROM 
    customer c
    JOIN orders o ON c.c_custkey = o.o_custkey
    JOIN lineitem l ON o.o_orderkey = l.l_orderkey
    JOIN part p ON l.l_partkey = p.p_partkey
    JOIN supplier s ON l.l_suppkey = s.s_suppkey
    JOIN partsupp ps ON l.l_partkey = ps.ps_partkey AND l.l_suppkey = ps.ps_suppkey
    JOIN nation n1 ON c.c_nationkey = n1.n_nationkey
    JOIN nation n2 ON s.s_nationkey = n2.n_nationkey
    JOIN region r1 ON n1.n_regionkey = r1.r_regionkey
    JOIN region r2 ON n2.n_regionkey = r2.r_regionkey
WHERE 
    o.o_orderdate >= '1995-01-01'
    AND o.o_orderdate < '1996-01-01'
    AND l.l_shipdate >= o.o_orderdate
    AND p.p_size BETWEEN 10 AND 50
GROUP BY 
    c.c_name, s.s_name, p.p_name, n1.n_name, n2.n_name, r1.r_name, r2.r_name
HAVING 
    total_revenue > 500
ORDER BY 
    total_revenue DESC
LIMIT 200;
