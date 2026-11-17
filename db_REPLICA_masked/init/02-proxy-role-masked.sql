\getenv proxy_password PROXY_READONLY_PASSWORD_REPLICAMASKED_DB

CREATE ROLE proxy_readonly WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'proxy_password';

GRANT CONNECT ON DATABASE "Replica" TO proxy_readonly;

-- Prevent ordinary database roles from creating objects
-- in the public schema.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO proxy_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO proxy_readonly;

ALTER DEFAULT PRIVILEGES FOR ROLE replica_user IN SCHEMA public
    GRANT SELECT ON TABLES TO proxy_readonly;