-- Проверка после загрузки (Блок 1), от имени postgres. Безопасно: пробная выдача внутри транзакции и откатывается.
SELECT 'institutions' AS what, count(*) FROM edu.institution
UNION ALL SELECT 'schools',      count(*) FROM edu.v_school
UNION ALL SELECT 'colleges',     count(*) FROM edu.institution i JOIN edu.institution_category c USING (category_id) WHERE c.code='college'
UNION ALL SELECT 'technikums',   count(*) FROM edu.institution i JOIN edu.institution_category c USING (category_id) WHERE c.code='technikum'
UNION ALL SELECT 'draw_sequence',count(*) FROM edu.draw_sequence
UNION ALL SELECT 'distinct sets',count(*) FROM (SELECT DISTINCT institution_id, grade FROM edu.draw_sequence) x;
-- ожидается: 38329 / 35202 / 2079 / 1048 / 128780 / 128780

SELECT edu.audit();            -- ожидается "ok": true, n_drawn 0, total 128780, version seq-2026-12-05-d2c3705c

BEGIN;
  SELECT draw_no, lap, class_no, region, locality, short_name FROM edu.draw(3);   -- три набора, draw_no 0, 1, 2
  SELECT n_drawn FROM edu.draw_cursor;                                            -- 3
ROLLBACK;
SELECT n_drawn FROM edu.draw_cursor;                                              -- снова 0
