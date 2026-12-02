SELECT *
FROM company_name AS cn1
JOIN movie_companies AS mc1 ON cn1.id = mc1.company_id
JOIN title AS t1 ON t1.id = mc1.movie_id
JOIN kind_type AS kt1 ON kt1.id = t1.kind_id
JOIN movie_info_idx AS mi_idx1 ON t1.id = mi_idx1.movie_id
JOIN info_type AS it1 ON it1.id = mi_idx1.info_type_id
JOIN movie_link AS ml ON t1.id = ml.movie_id
JOIN link_type AS lt ON lt.id = ml.link_type_id
JOIN title AS t2 ON t2.id = ml.linked_movie_id
JOIN kind_type AS kt2 ON kt2.id = t2.kind_id
JOIN movie_info_idx AS mi_idx2 ON t2.id = mi_idx2.movie_id
JOIN info_type AS it2 ON it2.id = mi_idx2.info_type_id
JOIN movie_companies AS mc2 ON t2.id = mc2.movie_id
JOIN company_name AS cn2 ON cn2.id = mc2.company_id;
