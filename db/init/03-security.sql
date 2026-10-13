-- 03-security.sql
-- Pagila sandbox: restricted database identity for the deterministic Python proxy.
-- Run as a database administrator, connected to the pagila database.
-- Safe to reapply to an existing installation; review existing role memberships
-- and other grants separately before treating the environment as hardened.

-- Fail instead of partially applying the configuration.
BEGIN;

-- Limit object creation by ordinary database users.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- PostgreSQL does not support CREATE ROLE IF NOT EXISTS.
DO $role$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ai_proxy_user') THEN
        CREATE ROLE ai_proxy_user LOGIN;
    END IF;
END
$role$;

-- Reassert the restricted role attributes even if it already exists.
ALTER ROLE ai_proxy_user WITH
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOINHERIT
    NOREPLICATION
    NOBYPASSRLS
    CONNECTION LIMIT 5;

-- Remove potentially broader direct grants before applying column-level grants.
-- This does not remove privileges inherited through PUBLIC or other memberships.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM ai_proxy_user;

-- Remove existing column-level grants for this role.
-- This ensures outdated column permissions do not persist.
DO $revoke_columns$
DECLARE
    item RECORD;
BEGIN
    FOR item IN
        SELECT DISTINCT
            n.nspname AS schema_name,
            c.relname AS table_name,
            a.attname AS column_name
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_roles r ON r.rolname = 'ai_proxy_user'
        WHERE n.nspname = 'public'
          AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND has_column_privilege(
              'ai_proxy_user',
              c.oid,
              a.attname,
              'SELECT'
          )
    LOOP
        EXECUTE format(
            'REVOKE SELECT (%I) ON TABLE %I.%I FROM ai_proxy_user',
            item.column_name,
            item.schema_name,
            item.table_name
        );
    END LOOP;
END
$revoke_columns$;

REVOKE ALL PRIVILEGES ON SCHEMA public FROM ai_proxy_user;

GRANT CONNECT ON DATABASE pagila TO ai_proxy_user;
GRANT USAGE ON SCHEMA public TO ai_proxy_user;

-- Match the SQLValidator's approved columns (not whole-table SELECT grants).
GRANT SELECT (
    film_id, title, description, release_year,
    rental_duration, rental_rate, length,
    replacement_cost, rating
) ON TABLE public.film TO ai_proxy_user;

GRANT SELECT (actor_id, first_name, last_name)
ON TABLE public.actor TO ai_proxy_user;

GRANT SELECT (category_id, name)
ON TABLE public.category TO ai_proxy_user;

GRANT SELECT (actor_id, film_id)
ON TABLE public.film_actor TO ai_proxy_user;

GRANT SELECT (film_id, category_id)
ON TABLE public.film_category TO ai_proxy_user;

GRANT SELECT (inventory_id, film_id, store_id)
ON TABLE public.inventory TO ai_proxy_user;

GRANT SELECT (
    rental_id, rental_date, inventory_id, customer_id, return_date
) ON TABLE public.rental TO ai_proxy_user;

GRANT SELECT (
    payment_id, customer_id, rental_id, amount, payment_date
) ON TABLE public.payment TO ai_proxy_user;

-- This Pagila SECURITY DEFINER function is not required by the proxy.
-- Removing PUBLIC access affects all ordinary roles, not only ai_proxy_user.
REVOKE EXECUTE ON FUNCTION public.rewards_report(integer, numeric) FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION public.rewards_report(integer, numeric) FROM ai_proxy_user;

-- Defaults apply to NEW connections as this role to this database.
ALTER ROLE ai_proxy_user IN DATABASE pagila
    SET default_transaction_read_only = on;
ALTER ROLE ai_proxy_user IN DATABASE pagila
    SET statement_timeout = '5s';

COMMIT;

-- NOTE: No password is stored in source control. Set one using an
-- administrator-only deployment step and pass it to the proxy as a secret.
-- NOTE: These defaults are not immutable security boundaries; use a
-- restricted login, read-only transactions, and per-query controls in the
-- executor, and verify actual privileges under a fresh ai_proxy_user login.
