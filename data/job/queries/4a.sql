SELECT *
FROM info_type AS it
JOIN movie_info_idx AS mi_idx ON it.id = mi_idx.info_type_id
JOIN title AS t ON t.id = mi_idx.movie_id
JOIN movie_keyword AS mk ON t.id = mk.movie_id
JOIN keyword AS k ON k.id = mk.keyword_id;
