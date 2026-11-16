import os
import time
import psycopg
from psycopg import sql


REPLICAS = {
    "MASKED": {
        "host": "db_REPLICA_masked",
        "password_env": "MASKED_REPLICA_READONLY_PASSWORD",
    },
    "FULL": {
        "host": "db_REPLICA_full",
        "password_env": "FULL_REPLICA_READONLY_PASSWORD",
    },
}


def provision_replica(name, config):
    readonly_password = os.environ[config["password_env"]]

    # Administrative credentials are supplied at runtime.
    connection_args = {
        "host": config["host"],
        "port": 5432,
        "dbname": "Replica",
        "user": os.environ["REPLICA_ADMIN_USER"],
        "password": os.environ["REPLICATOR_REPLICA_"+str(name)+"DB_PASSWORD"],
        "connect_timeout": 5,
    }

    MASKED_REPLICA_READONLY_PASSWORD

    for attempt in range(1, 11):
        try:
            with psycopg.connect(**connection_args) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT 1 FROM pg_roles WHERE rolname = %s",
                        ("proxy_readonly",),
                    )

                    if cur.fetchone() is None:
                        cur.execute(
                            "CREATE ROLE proxy_readonly "
                            "WITH LOGIN NOSUPERUSER NOCREATEDB "
                            "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                        )

                    # SQL identifiers cannot be query parameters.
                    # The password is safely escaped using psycopg.sql.Literal.
                    cur.execute(
                        sql.SQL(
                            "ALTER ROLE {} WITH LOGIN "
                            "NOSUPERUSER NOCREATEDB NOCREATEROLE "
                            "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                        ).format(
                            sql.Identifier("proxy_readonly"),
                            sql.Literal(readonly_password),
                        )
                    )

                    cur.execute(
                        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                            sql.Identifier("Replica"),
                            sql.Identifier("proxy_readonly"),
                        )
                    )

                    cur.execute(
                        "GRANT USAGE ON SCHEMA public TO proxy_readonly"
                    )

                    cur.execute(
                        "GRANT SELECT ON ALL TABLES IN SCHEMA public "
                        "TO proxy_readonly"
                    )

                    cur.execute(
                        "ALTER DEFAULT PRIVILEGES FOR ROLE replica_user "
                        "IN SCHEMA public GRANT SELECT ON TABLES "
                        "TO proxy_readonly"
                    )

            print(f"{name} replica provisioning completed.", flush=True)
            return

        except (psycopg.OperationalError, psycopg.errors.InternalError_) as exc:
            if isinstance(exc, psycopg.errors.InternalError_) and exc.sqlstate != "XX000":
                raise
            if attempt == 10:
                raise
            print(
                f"{name} replica not ready; retrying "
                f"({attempt}/10).",
                flush=True,
            )
            time.sleep(3)


if __name__ == "__main__":
    try:
        for replica_name, replica_config in REPLICAS.items():
            provision_replica(replica_name, replica_config)
        print("All replica roles provisioned successfully.", flush=True)

    except psycopg.OperationalError as exc:
        print("something went wrong with database connection.", flush=True)
