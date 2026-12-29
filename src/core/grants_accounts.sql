-- Privileges in the accounts database (ADR-0006, ADR-0008).
--
-- Applied after every "migrate" (core/apps.py), also for each new test
-- database. Idempotent: everything is revoked first and granted again.
--
-- Only the web process works here. The worker has no CONNECT privilege on
-- this database at all (docker/db/10-app-role.sh) and no table privileges
-- either, as a second layer.

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM kindly_web, kindly_worker;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM kindly_web, kindly_worker;

-- Django and allauth tables (accounts, sessions, MFA, cache ...).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kindly_web;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO kindly_web;
REVOKE ALL ON django_migrations FROM kindly_web;

-- Security log (ADR-0013): the web process may only add entries and read
-- them, never change or delete them. Old entries are removed by the
-- housekeeping job (owner role).
REVOKE UPDATE, DELETE, TRUNCATE ON security_event FROM kindly_web;
-- Audit log (ADR-0148): likewise only added and read.
REVOKE UPDATE, DELETE, TRUNCATE ON audit_event FROM kindly_web;
