SELECT *
FROM complete_cast AS cc
JOIN comp_cast_type AS cct1 ON cct1.id = cc.status_id
JOIN title AS t ON t.id = cc.movie_id
JOIN kind_type AS kt ON kt.id = t.kind_id
JOIN movie_info AS mi ON t.id = mi.movie_id
JOIN info_type AS it1 ON it1.id = mi.info_type_id
JOIN movie_keyword AS mk ON t.id = mk.movie_id
JOIN keyword AS k ON k.id = mk.keyword_id
JOIN movie_companies AS mc ON t.id = mc.movie_id
JOIN company_name AS cn ON cn.id = mc.company_id
JOIN company_type AS ct ON ct.id = mc.company_type_id;
