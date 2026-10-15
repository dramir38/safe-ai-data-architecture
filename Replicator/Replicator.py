import sqlite3 # for sqlite
from unittest import case

import FastAPI # for UI/other python programs
import psycopg # for postgresql
import os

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







#main
if __name__ == '__main__':

    print("hello world") # this is so my ide isnt mad at the syntax

pass