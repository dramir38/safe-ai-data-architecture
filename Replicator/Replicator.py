import FastAPI # for UI/other python programs
import psycopg # for postgresql
import os, tempfile

app = FastAPI()  # KEEP THIS HERE FOR REASONS

# establish functions for replication
def User_Replicate_Database():

    return

def Complete_Replicate_Database():

    """SELECT table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
  AND table_type = 'BASE TABLE';
"""

    return



# establish connection to both databases
repdb = psycopg.connect(os.environ["REP_DB"])
maindb = psycopg.connect(os.environ["MAIN_DB"])


 # --- phase 1: read the whole database from one snapshot ---
    maindb.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    maindb.read_only = True

    spool = {}
    with maindb.cursor() as maincur:
        for table, cols in schema.items():            # cols = non-generated columns only
            col_sql = sql.SQL(", ").join(sql.Identifier(c[0]) for c in cols)
            f = tempfile.TemporaryFile()               # lives on disk, deleted automatically
            query = sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(
                col_sql, sql.Identifier(table))
            with maincur.copy(query) as copy:
                for chunk in copy:
                    f.write(bytes(chunk))
            f.seek(0)
            spool[table] = (f, col_sql)

# receive update request with user role

            # NOTE: these are the user roles we are using ->  "user", "manager", "admin"

# decide which replication function to use based on user role in update request
match user_role:
    case user_role == "user":
        User_Replicate_Database()
    case user_role == "manager":
        Complete_Replicate_Database()
    case user_role == "admin":
        Complete_Replicate_Database()

# close db connections
repdb.close()
maindb.close()


# should i keep tables and refresh data, or should i rebuild database completely from scratch?
# should i have a database per user role or a singular replicated instance?

#BUILDING: 1. tables, 2. types, 3. columns, 4. data


"""OK START HERE FOR REPLICATION LOGIC"""

with (maindb.cursor() as maincur, repdb.cursor() as repcur):

    repcur.execute("DROP SCHEMA public CASCADE; "
                   "CREATE SCHEMA public;"
                   "CREATE EXTENSION IF NOT EXISTS vector;")

    maincur.execute("SELECT * FROM users")


    maincur.execute("""
        SELECT c.relname,
               a.attname,
               format_type(a.atttypid, a.atttypmod),
               a.attnotnull
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname = 'public'
          AND c.relkind IN ('r', 'p')      -- ordinary and partitioned tables
          AND NOT c.relispartition         -- exclude the partitions themselves
          AND a.attnum > 0                 -- skip system columns
          AND NOT a.attisdropped           -- skip dropped columns
          AND a.attgenerated = ''          -- skip generated columns (e.g. film.length_hours)
        ORDER BY c.relname, a.attnum
    """)
    rows = cur.fetchall()

# group into {table: [(column, type, not_null), ...]}
schema = {}
for table, col, typ, notnull in rows:
    schema.setdefault(table, []).append((col, typ, notnull))

tables = list(schema)   # plain list of table names





#main
if __name__ == '__main__':

    print("hello world") # this is so my ide isnt mad at the syntax

    #TEST REFRESH REQUEST HERE

    # establish connection to both databases
    repdb = psycopg.connect(os.environ["REP_DB"])
    maindb = psycopg.connect(os.environ["MAIN_DB"])

    """
    repdb.cursor().execute("SQL HERE")
    maindb.cursor().execute("SQL HERE")
    """


    # decide which replication function to use based on user role in update request
    match user_role:
        case user_role == "user":
            User_Replicate_Database()
        case user_role == "manager":
            Complete_Replicate_Database()
        case user_role == "admin":
            Complete_Replicate_Database()

    # close db connections
    repdb.close()
    maindb.close()

pass