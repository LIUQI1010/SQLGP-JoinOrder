SELECT *
FROM company_type AS ct
JOIN movie_companies AS mc ON ct.id = mc.company_type_id
JOIN title AS t ON t.id = mc.movie_id
JOIN movie_info AS mi ON t.id = mi.movie_id
JOIN info_type AS it ON it.id = mi.info_type_id;
