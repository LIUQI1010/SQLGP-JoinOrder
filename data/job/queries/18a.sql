SELECT *
FROM cast_info AS ci
JOIN title AS t ON t.id = ci.movie_id
JOIN movie_info AS mi ON t.id = mi.movie_id
JOIN info_type AS it1 ON it1.id = mi.info_type_id
JOIN movie_info_idx AS mi_idx ON t.id = mi_idx.movie_id
JOIN info_type AS it2 ON it2.id = mi_idx.info_type_id
JOIN name AS n ON n.id = ci.person_id;
