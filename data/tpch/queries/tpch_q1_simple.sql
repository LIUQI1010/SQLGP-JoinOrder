-- TPC-H query 1: star join over 4 tables
-- customer - orders - lineitem - nation

SELECT 
    c.c_name,
    n.n_name,
    COUNT(*) as order_count,
    SUM(l.l_quantity) as total_quantity
FROM 
    customer c
    JOIN orders o ON c.c_custkey = o.o_custkey
    JOIN lineitem l ON o.o_orderkey = l.l_orderkey
    JOIN nation n ON c.c_nationkey = n.n_nationkey
WHERE 
    o.o_orderdate >= '1995-01-01'
    AND o.o_orderdate < '1996-01-01'
GROUP BY 
    c.c_name, n.n_name
ORDER BY 
    total_quantity DESC
LIMIT 100;
