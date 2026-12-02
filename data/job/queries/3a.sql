SELECT *
FROM keyword AS k
JOIN movie_keyword AS mk ON k.id = mk.keyword_id
JOIN title AS t ON t.id = mk.movie_id
JOIN movie_info AS mi ON t.id = mi.movie_id;
