#!/bin/sh
# Runs once when the database cluster is created (ADR-0004, ADR-0006).
#
# The application never uses the PostgreSQL superuser: a superuser bypasses
# Row-Level Security and every other permission check. Three roles instead:
#
#   kindly_owner   owns both databases and all tables, runs migrations.
#                  CREATEDB only so the test runner can create its test
#                  database; a production setup drops it.
#   kindly_web     web process; privileges are granted in src/core/grants.sql.
#   kindly_worker  import worker; privileges are granted in src/core/grants.sql.
#
# kindly_owner may switch to the other two roles (SET ROLE) but does not
# inherit their privileges or policies. The tests use this to run as the
# real web and worker roles.
#
# Two databases (ADR-0008):
#   kindly_accounts  who someone is (accounts, email, MFA, sessions).
#                    Only kindly_web may connect; the worker may not.
#   kindly_data      health data under a pseudonym. kindly_web and
#                    kindly_worker may connect.
set -eu

owner_password="$(cat /run/kindly-secrets/owner_password)"
web_password="$(cat /run/kindly-secrets/web_password)"
worker_password="$(cat /run/kindly-secrets/worker_password)"

# Which databases this server holds (stage 3 of ADR-0008, DA-17): both by
# default; "accounts" or "data" for a server of its own (compose.split.yaml).
databases="${KINDLY_DATABASES:-accounts data}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v owner_password="$owner_password" \
     -v web_password="$web_password" \
     -v worker_password="$worker_password" <<'SQL'
CREATE ROLE kindly_owner LOGIN CREATEDB PASSWORD :'owner_password';
CREATE ROLE kindly_web LOGIN PASSWORD :'web_password';
CREATE ROLE kindly_worker LOGIN PASSWORD :'worker_password';
GRANT kindly_web, kindly_worker TO kindly_owner WITH INHERIT FALSE, SET TRUE;
SQL

case " $databases " in *" accounts "*)
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
SELECT 'CREATE DATABASE kindly_accounts' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'kindly_accounts')\gexec
ALTER DATABASE kindly_accounts OWNER TO kindly_owner;
REVOKE ALL ON DATABASE kindly_accounts FROM PUBLIC;
GRANT CONNECT ON DATABASE kindly_accounts TO kindly_web;
\connect kindly_accounts
ALTER SCHEMA public OWNER TO kindly_owner;
SQL
;; esac

case " $databases " in *" data "*)
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
SELECT 'CREATE DATABASE kindly_data OWNER kindly_owner' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'kindly_data')\gexec
ALTER DATABASE kindly_data OWNER TO kindly_owner;
REVOKE ALL ON DATABASE kindly_data FROM PUBLIC;
GRANT CONNECT ON DATABASE kindly_data TO kindly_web, kindly_worker;
\connect kindly_data
ALTER SCHEMA public OWNER TO kindly_owner;
SQL
;; esac

# Time limits and JIT per role (ADR-0114).
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /kindly/roles.sql
