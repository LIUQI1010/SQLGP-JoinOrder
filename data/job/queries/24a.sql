SELECT *
FROM aka_name AS an
JOIN name AS n ON n.id = an.person_id
JOIN cast_info AS ci ON n.id = ci.person_id
JOIN title AS t ON t.id = ci.movie_id
JOIN movie_info AS mi ON t.id = mi.movie_id
JOIN info_type AS it ON it.id = mi.info_type_id
JOIN movie_companies AS mc ON t.id = mc.movie_id
JOIN company_name AS cn ON cn.id = mc.company_id
JOIN movie_keyword AS mk ON t.id = mk.movie_id
JOIN keyword AS k ON k.id = mk.keyword_id
JOIN role_type AS rt ON rt.id = ci.role_id
JOIN char_name AS chn ON chn.id = ci.person_role_id;
