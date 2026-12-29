-- Settings per role (ADR-0100, ADR-0114). Idempotent: run when the cluster is
-- created (10-app-role.sh) and on every deploy (deploy/deploy.sh), as postgres.
-- They hold for every connection of the role, also a shell or psql; the
-- application sets the same per process (config/settings.py, TIME_LIMITS).
--
-- jit off: the Row-Level Security policies make short queries look expensive,
--   and the compilation then costs ten times the query (DA-15, E6).
-- Time limits (DA-08, E7): a hanging statement or an open transaction must not
--   hold locks and connections. Longer work sets more with SET LOCAL.
ALTER ROLE kindly_web SET jit = off;
ALTER ROLE kindly_web SET statement_timeout = '30s';
ALTER ROLE kindly_web SET lock_timeout = '5s';
ALTER ROLE kindly_web SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE kindly_worker SET jit = off;
ALTER ROLE kindly_worker SET statement_timeout = '5min';
ALTER ROLE kindly_worker SET idle_in_transaction_session_timeout = '10min';
ALTER ROLE kindly_owner SET lock_timeout = '10s';
