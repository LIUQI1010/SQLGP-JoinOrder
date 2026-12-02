-- TPC-H query 2: supply chain join over 5 tables
-- supplier - partsupp - part - lineitem - nation

SELECT 
    s.s_name,
    p.p_name,
    n.n_name,
    COUNT(*) as supply_count,
    AVG(l.l_extendedprice) as avg_price
FROM 
    supplier s
    JOIN partsupp ps ON s.s_suppkey = ps.ps_suppkey
    JOIN part p ON ps.ps_partkey = p.p_partkey
    JOIN lineitem l ON p.p_partkey = l.l_partkey AND s.s_suppkey = l.l_suppkey
    JOIN nation n ON s.s_nationkey = n.n_nationkey
WHERE 
    p.p_type LIKE '%STEEL%'
    AND l.l_shipdate >= '1995-01-01'
    AND l.l_shipdate < '1996-01-01'
GROUP BY 
    s.s_name, p.p_name, n.n_name
ORDER BY 
    avg_price DESC
LIMIT 100;
