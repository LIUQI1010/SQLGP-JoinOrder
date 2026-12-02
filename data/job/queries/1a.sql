SELECT *
FROM company_type AS ct
JOIN movie_companies AS mc ON ct.id = mc.company_type_id
JOIN title AS t ON t.id = mc.movie_id
JOIN movie_info_idx AS mi_idx ON t.id = mi_idx.movie_id
JOIN info_type AS it ON it.id = mi_idx.info_type_id;
