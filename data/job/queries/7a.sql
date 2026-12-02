SELECT *
FROM aka_name AS an
JOIN name AS n ON n.id = an.person_id
JOIN person_info AS pi ON n.id = pi.person_id
JOIN cast_info AS ci ON n.id = ci.person_id
JOIN title AS t ON t.id = ci.movie_id
JOIN movie_link AS ml ON ml.linked_movie_id = t.id
JOIN link_type AS lt ON lt.id = ml.link_type_id
JOIN info_type AS it ON it.id = pi.info_type_id;
