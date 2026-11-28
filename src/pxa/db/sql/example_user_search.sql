-- 복잡한 조회의 예시 SQL (요구사항 7)
-- 단일 테이블 CRUD 가 아닌, 조인/집계/조건검색 등은 이렇게 .sql 로 분리한다.
-- 바인드 파라미터는 :name 형식을 사용한다.
SELECT u.id,
       u.username,
       u.email,
       u.created_at
  FROM users u
 WHERE (:keyword IS NULL OR u.username LIKE '%' || :keyword || '%')
 ORDER BY u.created_at DESC
 LIMIT :limit OFFSET :offset;
