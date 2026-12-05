-- Run as the edu_app login through the Supabase session pooler.
\set ON_ERROR_STOP on

SELECT
  ((result->>'ok') = 'true')::text AS audit_ok,
  ((result->>'version') = 'seq-2026-12-05-d2c3705c')::text AS version_ok
FROM (SELECT edu.audit() AS result) AS audit_result
\gset
\if :audit_ok
  \echo 'PASS: edu.audit() reports ok.'
\else
  \echo 'FAIL: edu.audit() did not report ok.'
  \quit 4
\endif
\if :version_ok
  \echo 'PASS: sequence version matches.'
\else
  \echo 'FAIL: sequence version does not match.'
  \quit 4
\endif

BEGIN;
SELECT (count(*) = 1)::text AS draw_ok FROM edu.draw(1)
\gset
\if :draw_ok
  \echo 'PASS: edu.draw(1) returned one row.'
\else
  \echo 'FAIL: edu.draw(1) did not return one row.'
  \quit 4
\endif
ROLLBACK;

SELECT ((edu.audit()->>'n_drawn')::bigint = 0)::text AS cursor_ok
\gset
\if :cursor_ok
  \echo 'PASS: draw cursor returned to zero after rollback.'
\else
  \echo 'FAIL: draw cursor did not return to zero.'
  \quit 4
\endif

SELECT
  has_table_privilege(current_user, 'edu.institution', 'SELECT')::text AS can_read_edu_table,
  has_table_privilege(current_user, 'edu.draw_cursor', 'UPDATE')::text AS can_update_cursor,
  has_schema_privilege(current_user, 'auth', 'USAGE')::text AS can_use_auth_schema
\gset
\if :can_read_edu_table
  \echo 'FAIL: edu_app can read edu.institution directly.'
  \quit 4
\else
  \echo 'PASS: direct table reads are denied.'
\endif
\if :can_update_cursor
  \echo 'FAIL: edu_app can update edu.draw_cursor directly.'
  \quit 4
\else
  \echo 'PASS: direct cursor updates are denied.'
\endif
\if :can_use_auth_schema
  \echo 'FAIL: edu_app can use the auth schema.'
  \quit 4
\else
  \echo 'PASS: auth.users is inaccessible because auth schema usage is denied.'
\endif
