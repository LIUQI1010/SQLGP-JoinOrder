SELECT *
FROM cast_info AS ci
JOIN name AS n ON n.id = ci.person_id
JOIN title AS t ON ci.movie_id = t.id
JOIN movie_keyword AS mk ON t.id = mk.movie_id
JOIN keyword AS k ON mk.keyword_id = k.id
JOIN movie_companies AS mc ON t.id = mc.movie_id
JOIN company_name AS cn ON mc.company_id = cn.id;
