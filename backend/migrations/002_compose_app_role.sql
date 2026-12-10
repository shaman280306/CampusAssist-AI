-- CampusAssist AI — Non-Superuser Application Role for Docker Compose RLS Enforcement
-- Executed after 001_postgres_schema.sql via /docker-entrypoint-initdb.d/02-app-role.sql.
-- Ensures FastAPI connects as a non-owner, NOBYPASSRLS role so PostgreSQL RLS policies
-- on tenant-owned tables are genuinely enforced instead of bypassed by a superuser.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'campusassist_app') THEN
        CREATE ROLE campusassist_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOREPLICATION
            NOBYPASSRLS
            PASSWORD 'campusassist_app_dev';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE campusassist TO campusassist_app;
GRANT USAGE ON SCHEMA public TO campusassist_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO campusassist_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO campusassist_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO campusassist_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO campusassist_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO campusassist_app;
