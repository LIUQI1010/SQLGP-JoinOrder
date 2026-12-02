SELECT *
FROM aka_name AS an
JOIN name AS n ON an.person_id = n.id
JOIN cast_info AS ci ON n.id = ci.person_id
JOIN title AS t ON ci.movie_id = t.id
JOIN movie_companies AS mc ON t.id = mc.movie_id
JOIN company_name AS cn ON mc.company_id = cn.id
JOIN role_type AS rt ON ci.role_id = rt.id
JOIN char_name AS chn ON chn.id = ci.person_role_id;
