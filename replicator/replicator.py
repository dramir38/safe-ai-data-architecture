import os, tempfile, psycopg, schedule, time, traceback, httpx
from datetime import datetime, timezone
from psycopg import sql
from sanitize import load_rules, validate_rules, make_line_masker, fetch_key_info, masking_plan
#from backend.audit import log_event

MODES = ("full", "masked")

SCHEMA_SQL = """
    SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_attribute a ON a.attrelid = c.oid
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relispartition
      AND a.attnum > 0 AND NOT a.attisdropped AND a.attgenerated = ''
    ORDER BY c.relname, a.attnum
"""

WIPE_SQL = """
DO $$
DECLARE tbls text;
BEGIN
  SELECT string_agg(format('%I.%I', n.nspname, c.relname), ', ') INTO tbls
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relispartition;
  IF tbls IS NOT NULL THEN EXECUTE 'TRUNCATE TABLE ' || tbls; END IF;
END $$;
"""


def replicate(mode: str, db_destination: str, rules_path: str = "rules.json") -> dict:
    # handles modes that dont exist gracefully
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode!r}")

    # defines connections for databases makes it impossible to write to the main database
    main_dsn = os.environ["MAIN_DB"]
    rep_dsn = os.environ[db_destination]
    assert main_dsn != rep_dsn, "refusing to wipe the source"

    # loads and formats rules.json for masked replications
    rules = load_rules(rules_path) if mode == "masked" else {}
    spool, counts, schema = {}, {}, {}

    #keys_cols = set()

    try:
        # ---- phase 1: freeze the main database, force connection to readonly mode, and copy raw data to temp tables ----
        with psycopg.connect(main_dsn) as maindb:
            maindb.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            maindb.read_only = True
            with maindb.cursor() as cur:
                cur.execute(SCHEMA_SQL)
                for table, col, typ, notnull in cur.fetchall():
                    schema.setdefault(table, []).append((col, typ, notnull))

                key_cols = set()
                if mode == "masked":
                    key_cols, fk_pairs = fetch_key_info(cur)
                    validate_rules(rules, schema, fk_pairs)          # fails before any data moves
                    print("Masking plan:", masking_plan(rules, key_cols))   # fails before any data moves

                #writes replicated data to a tempfile per table column if the column follows certain rules
                for table, cols in schema.items():
                    col_sql = sql.SQL(", ").join(sql.Identifier(c) for c, _, _ in cols)
                    query = sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(
                        col_sql, sql.Identifier(table))
                    f = tempfile.TemporaryFile()
                    rows = 0
                    with cur.copy(query) as copy:
                        for chunk in copy:
                            data = bytes(chunk)
                            rows += data.count(b"\n")
                            f.write(data)
                    f.seek(0)
                    spool[table], counts[table] = f, rows
        # main connection is closed here, so the snapshot is released

        # ---- phase 2: wipe the replica and load, masking where the rules say ----
        with psycopg.connect(rep_dsn) as repdb, repdb.cursor() as cur:
            cur.execute("SET LOCAL session_replication_role = replica")
            cur.execute(WIPE_SQL)

            # reads data from temp file "f" and runs it against the replica
            for table, f in spool.items():
                cols = schema[table]
                col_sql = sql.SQL(", ").join(sql.Identifier(c) for c, _, _ in cols)
                query = sql.SQL("COPY {} ({}) FROM STDIN").format(
                    sql.Identifier(table), col_sql)

                # Enables masking if required based on masking rules
                masker = None
                if mode == "masked" and table in rules:
                    masker = make_line_masker(table, cols, rules[table], key_cols)

                # runs queries against the replica and splits replicated data to a specified buffer sizes (64KB)
                with cur.copy(query) as copy:
                    if masker is None:                 # full mode, or a table with no rules
                        while chunk := f.read(65536):
                            copy.write(chunk)
                    else:
                        buf = []
                        for line in f:
                            buf.append(masker(line))
                            if len(buf) >= 1000:
                                copy.write(b"".join(buf))
                                buf.clear()
                        if buf:
                            copy.write(b"".join(buf))
            # leaving the with block commits; any error rolls the replica back
    finally:
        for f in spool.values():
            f.close()

    # returns information on how much data has bee replicated
    print(f"Replication complete ({mode})")
    for table, rows in sorted(counts.items()):
        print(f"  {table}: {rows} rows")
    return counts

    # defines function for how to format report messages to the backend
def report_replication(event: str, completion: bool, message: str | None = None) -> None:
    payload = {
        "event": event,
        "datetime_completion": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "completion": completion,
        "message": message,
    }

    try:
        response = httpx.post(
            "http://backend:8003/api/replication_complete",
            json=payload,
            headers={"X-Replication-Key": os.environ["REPLICATION_API_KEY"]},
            timeout=10.0,
        )
        response.raise_for_status()
        print("Replication logged:", response.json()["response"])

    except httpx.HTTPStatusError as error:
        # The API answered, but rejected the request (401, 422, etc.)
        print(f"API rejected the log: {error.response.status_code} {error.response.text}")

    except httpx.RequestError as error:
        # The API couldn't be reached (down, wrong URL, timeout)
        print(f"Could not reach the API: {error}")

# defines the main replication flow, replicate to both replicas in each replicas required mode, print when both replications are complete ie a full replication cycle.
def replication_subroutine():
    try:
        # forces replication to happen to different databases.
        assert os.environ["REP_DB_full"] != os.environ["REP_DB_masked"], \
            "both replication passes are happening to the same replica database. Force different databases for the different replication types."

        # actual replication of both dbs
        replicate("full", "REP_DB_full")
        replicate("masked", "REP_DB_masked")

        # logging and terminal output of successful replication
        print("\n----------FULL REPLICATION FINISHED---------- :" + str(datetime.now(timezone.utc).isoformat(timespec="seconds")), flush=True)
        # logging is not working
        report_replication("Full Replication Completed", True)

        return

    except Exception as error:
        # Log the replication failure
        print(f"An error occurred during replication: {error}", flush=True)
        traceback.print_exc()

        # Report the failure to the API
        report_replication(
            "Replication Failed",
            False,
            "An error occurred during replication, see terminal traceback for details."
        )

# main function that runs full replication cycles at given time intervals, default being once a minute relative to local time.
if __name__ == "__main__":

    replication_counter: int = 1

    # Defines scheduled function to repeat every 1 minute. Change value for different replication intervals
    schedule.every().minute.at(":00").do(replication_subroutine)

    # runs initial replication
    replication_subroutine()

    # checks if schedule function should run
    while True:
        schedule.run_pending()
        time.sleep(1)
