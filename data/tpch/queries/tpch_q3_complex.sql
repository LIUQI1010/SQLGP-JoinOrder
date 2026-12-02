-- TPC-H query 3: analytical join over 6 tables
-- customer - orders - lineitem - supplier - nation - region

SELECT 
    c.c_name,
    s.s_name,
    n.n_name,
    r.r_name,
    COUNT(*) as transaction_count,
    SUM(l.l_extendedprice * (1 - l.l_discount)) as total_revenue
FROM 
    customer c
    JOIN orders o ON c.c_custkey = o.o_custkey
    JOIN lineitem l ON o.o_orderkey = l.l_orderkey
    JOIN supplier s ON l.l_suppkey = s.s_suppkey
    JOIN nation n ON c.c_nationkey = n.n_nationkey
    JOIN region r ON n.n_regionkey = r.r_regionkey
WHERE 
    o.o_orderdate >= '1995-01-01'
    AND o.o_orderdate < '1996-01-01'
    AND l.l_shipdate >= o.o_orderdate
GROUP BY 
    c.c_name, s.s_name, n.n_name, r.r_name
HAVING 
    total_revenue > 1000
ORDER BY 
    total_revenue DESC
LIMIT 100;
