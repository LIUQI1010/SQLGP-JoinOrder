SELECT *
FROM info_type AS it1
JOIN movie_info AS mi ON it1.id = mi.info_type_id
JOIN title AS t ON t.id = mi.movie_id
JOIN kind_type AS kt ON kt.id = t.kind_id
JOIN movie_keyword AS mk ON t.id = mk.movie_id
JOIN keyword AS k ON k.id = mk.keyword_id
JOIN movie_info_idx AS mi_idx ON t.id = mi_idx.movie_id
JOIN info_type AS it2 ON it2.id = mi_idx.info_type_id;
