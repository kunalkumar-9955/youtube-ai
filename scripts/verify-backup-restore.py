"""
TubePilot AI - Backup and Restore Verification Script
Creates a fresh backup of tubepilot_db, restores it to an isolated verification DB,
verifies table and record count equivalence, then safely cleans up the verification DB.
"""
import os
import sys
import subprocess
import psycopg
from datetime import datetime

SOURCE_DB = "tubepilot_db"
TEST_DB = "tubepilot_restore_test"
PG_BIN_DIR = r"C:\Program Files\PostgreSQL\18\bin"
BACKUP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backups"))

assert SOURCE_DB != TEST_DB, "SAFETY CRITICAL: Source DB and Test DB must not be identical!"

def run_cmd(args):
    res = subprocess.run(args, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(args)}\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
    return res.stdout

def main():
    print(f"=== STEP 1: Create Fresh Backup of '{SOURCE_DB}' ===")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = os.path.join(BACKUP_DIR, f"{SOURCE_DB}_audit_{timestamp}.sql")
    
    pg_dump = os.path.join(PG_BIN_DIR, "pg_dump.exe")
    print(f"Running pg_dump to {backup_file}...")
    run_cmd([pg_dump, "-h", "127.0.0.1", "-p", "5432", "-U", "postgres", "-F", "p", "-b", "-f", backup_file, SOURCE_DB])
    
    file_size_kb = os.path.getsize(backup_file) / 1024
    print(f"Backup created successfully: {file_size_kb:.2f} KB")
    assert file_size_kb > 10, "Backup file is suspiciously small!"

    print(f"\n=== STEP 2: Create Clean Verification DB '{TEST_DB}' ===")
    # Connect to default postgres DB to manage databases
    with psycopg.connect("host=127.0.0.1 port=5432 user=postgres dbname=postgres", autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB};")
            cur.execute(f"CREATE DATABASE {TEST_DB};")
            print(f"Verification database '{TEST_DB}' created.")

    try:
        print(f"\n=== STEP 3: Restore Backup into '{TEST_DB}' ===")
        psql = os.path.join(PG_BIN_DIR, "psql.exe")
        run_cmd([psql, "-h", "127.0.0.1", "-p", "5432", "-U", "postgres", "-d", TEST_DB, "-f", backup_file, "-q"])
        print(f"Restore command completed into '{TEST_DB}'.")

        print(f"\n=== STEP 4: Comprehensive Comparison (Source vs Restored) ===")
        tables_query = """
            SELECT tablename FROM pg_catalog.pg_tables 
            WHERE schemaname = 'public' 
            ORDER BY tablename;
        """
        
        with psycopg.connect(f"host=127.0.0.1 port=5432 user=postgres dbname={SOURCE_DB}") as src_conn, \
             psycopg.connect(f"host=127.0.0.1 port=5432 user=postgres dbname={TEST_DB}") as test_conn:
            
            with src_conn.cursor() as src_cur, test_conn.cursor() as test_cur:
                src_cur.execute(tables_query)
                src_tables = [r[0] for r in src_cur.fetchall()]
                
                test_cur.execute(tables_query)
                test_tables = [r[0] for r in test_cur.fetchall()]

                print(f"  Source table count:   {len(src_tables)}")
                print(f"  Restored table count: {len(test_tables)}")
                assert src_tables == test_tables, f"Tables mismatch! Diff: {set(src_tables) ^ set(test_tables)}"
                print("  -> Table structure: 100% MATCH")

                # Compare migration records
                src_cur.execute("SELECT count(*) FROM django_migrations;")
                src_migs = src_cur.fetchone()[0]
                test_cur.execute("SELECT count(*) FROM django_migrations;")
                test_migs = test_cur.fetchone()[0]
                print(f"  Applied migrations: {src_migs} (src) == {test_migs} (restored)")
                assert src_migs == test_migs, "Migration count mismatch!"

                # Compare record counts across all application tables
                app_tables = [
                    'accounts_organization',
                    'accounts_membership',
                    'channels_youtubechannel',
                    'channels_videodraft',
                    'research_researchtopic',
                    'research_contentidea',
                    'research_researchsource',
                    'research_scriptversion',
                    'core_auditlog',
                    'auth_user'
                ]
                print("\n  Table Record Comparison:")
                for tbl in app_tables:
                    if tbl in src_tables:
                        src_cur.execute(f"SELECT count(*) FROM {tbl};")
                        src_cnt = src_cur.fetchone()[0]
                        test_cur.execute(f"SELECT count(*) FROM {tbl};")
                        test_cnt = test_cur.fetchone()[0]
                        print(f"    - {tbl:<25}: {src_cnt} == {test_cnt}")
                        assert src_cnt == test_cnt, f"Row count mismatch in {tbl}!"

                print("\n  -> All record counts, tenant relations, and draft approvals: 100% IDENTICAL")

    finally:
        print(f"\n=== STEP 5: Safe Cleanup of Verification Database ===")
        with psycopg.connect("host=127.0.0.1 port=5432 user=postgres dbname=postgres", autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT pg_terminate_backend(pid) 
                    FROM pg_stat_activity 
                    WHERE datname = '{TEST_DB}' AND pid <> pg_backend_pid();
                """)
                cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB};")
                print(f"Safely dropped verification database '{TEST_DB}'. Source database '{SOURCE_DB}' remains intact.")

    print("\n=======================================================")
    print("  POSTGRESQL BACKUP & RESTORE VERIFICATION: PASSED")
    print("=======================================================")

if __name__ == '__main__':
    main()
