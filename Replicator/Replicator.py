import sqlite3 # for sqlite
from unittest import case

import FastAPI # for UI/other python programs
import psycopg # for postgresql
import os

app = FastAPI()  # KEEP THIS HERE FOR REASONS

# establish functions for replication
def User_Replicate_Database():

    return

def Manager_Replicate_Database():

    return

def Admin_Replicate_Database():

    return

# establish connection to both databases
repdb = psycopg.connect(os.environ["REP_DB"])
maindb = psycopg.connect(os.environ["MAIN_DB"])

# receive update request with user role

            # NOTE: these are the user roles we are using ->  "user", "manager", "admin"

# decide which replication function to use based on user role in update request
match user_role:
    case user_role == "user":
        User_Replicate_Database()
    case user_role == "manager":
        Manager_Replicate_Database()
    case user_role == "admin":
        Admin_Replicate_Database()

# close db connections
repdb.close()
maindb.close()


"""___ SQLITE STUFF ___"""
#define user roles
#create default admin user account

"""___ AUTHENTICATION STUFF ___"""
#create account creation flow
#create account authentication flow

"""___ REPLICATION STUFF ___"""
#create replication rules
#create replication flow
#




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

pass