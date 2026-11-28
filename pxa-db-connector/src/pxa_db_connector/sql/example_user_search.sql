-- 복잡한 조회의 예시 SQL
-- 단일 테이블 CRUD 가 아닌 조인/집계/조건검색 등은 이렇게 .sql 로 분리한다.
-- 바인드 파라미터는 콜론 표기법을 사용한다 (주석에는 쓰지 말 것: text() 가 파싱함)
SELECT u.id,
       u.username,
       u.email
  FROM users u
 WHERE (:keyword IS NULL OR u.username LIKE '%' || :keyword || '%')
 ORDER BY u.id DESC
 LIMIT :limit OFFSET :offset
