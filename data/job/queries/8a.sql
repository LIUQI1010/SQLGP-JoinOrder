SELECT *
FROM aka_name AS an1
JOIN name AS n1 ON an1.person_id = n1.id
JOIN cast_info AS ci ON n1.id = ci.person_id
JOIN title AS t ON ci.movie_id = t.id
JOIN movie_companies AS mc ON t.id = mc.movie_id
JOIN company_name AS cn ON mc.company_id = cn.id
JOIN role_type AS rt ON ci.role_id = rt.id;
