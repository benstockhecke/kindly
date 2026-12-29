FROM postgres:18.7-trixie
COPY 10-app-role.sh /docker-entrypoint-initdb.d/
# Settings per role (ADR-0114), also applied on every deploy.
COPY roles.sql /kindly/roles.sql
# A failed statement is logged without the statement itself: it would carry values, pseudonyms and cache
# keys into the container log (test of 2026-12-07, DB-06; ADR-0013 promises logs without health data).
CMD ["postgres", "-c", "log_min_error_statement=panic"]
