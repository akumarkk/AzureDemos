#!/usr/bin/env python3
"""Oracle 19c connection test + schema/table listing.

Usage:
    python test_connection.py                      # test connection only
    python test_connection.py --schemas            # list schemas with table counts
    python test_connection.py --tables             # list tables of the connected user
    python test_connection.py --tables HR          # list tables of schema HR
    python test_connection.py --schemas --tables   # both
    python test_connection.py --all-schemas        # include Oracle-maintained schemas

Reads credentials from .env (see .env.example), QA variables by default.
Set ENV=DEV to use ORA19_DEV_*.
"""

import argparse
import os
import sys
from pathlib import Path

import oracledb
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")
ENV = os.getenv("ENV", "QA").upper()
PREFIX = f"ORA19_{ENV}_"


def connect() -> oracledb.Connection:
    host = os.getenv(PREFIX + "HOST")
    port = int(os.getenv(PREFIX + "PORT", "1521"))
    service = os.getenv(PREFIX + "SERVICE_NAME")
    user = os.getenv(PREFIX + "USER")
    password = os.getenv(PREFIX + "PASSWORD")

    print(f"Connecting: {user}@{host}:{port}/{service}")
    if not all([host, service, user, password]):
        sys.exit(f"FAIL missing {PREFIX}HOST / SERVICE_NAME / USER / PASSWORD in .env")

    return oracledb.connect(
        user=user, password=password, host=host, port=port,
        service_name=service, tcp_connect_timeout=15,
    )


def print_table(headers: list[str], rows: list[tuple]) -> None:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, v in enumerate(row):
            widths[i] = max(widths[i], len(str(v)))
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*(str(v) for v in row)))
    print(f"({len(rows)} rows)")


def _query(cur: oracledb.Cursor, sql: str) -> list[tuple] | None:
    """Run a query; return None if the user lacks privilege on the view."""
    try:
        cur.execute(sql)
        return cur.fetchall()
    except oracledb.DatabaseError:
        return None


def show_info(cur: oracledb.Cursor, conn: oracledb.Connection) -> None:
    ctx = ["DB_NAME", "DB_UNIQUE_NAME", "DB_DOMAIN", "CDB_NAME", "CON_NAME",
           "INSTANCE_NAME", "SERVER_HOST", "SERVICE_NAME", "SESSION_USER",
           "CURRENT_SCHEMA", "SID"]
    cur.execute("SELECT " + ", ".join(f"SYS_CONTEXT('USERENV','{c}')" for c in ctx) + " FROM dual")
    info = dict(zip(ctx, cur.fetchone()))

    print("OK   connected")
    print("\nConnection:")
    print_kv({
        "driver": f"python-oracledb {oracledb.__version__} "
                  f"({'thin' if conn.thin else 'thick'} mode)",
        "server version": conn.version,
        "session user": info["SESSION_USER"],
        "current schema": info["CURRENT_SCHEMA"],
        "service name": info["SERVICE_NAME"],
        "session id (SID)": info["SID"],
    })

    print("\nDatabase:")
    db = {
        "db name": info["DB_NAME"],
        "db unique name": info["DB_UNIQUE_NAME"],
        "db domain": info["DB_DOMAIN"],
        "container (CDB)": info["CDB_NAME"],
        "container (PDB/current)": info["CON_NAME"],
        "instance": info["INSTANCE_NAME"],
        "server host": info["SERVER_HOST"],
    }
    # PRODUCT_COMPONENT_VERSION is public; V$VERSION/V$DATABASE/V$INSTANCE need grants.
    rows = _query(cur, "SELECT product, version_full, status FROM product_component_version")
    if rows is None:  # version_full only exists in 18c+
        rows = _query(cur, "SELECT product, version, status FROM product_component_version")
    for i, (product, version, status) in enumerate(rows or []):
        db[f"component[{i}]"] = f"{product} {version} ({status})"
    rows = _query(cur, "SELECT banner_full FROM v$version WHERE ROWNUM = 1")
    if rows:
        db["banner"] = rows[0][0].replace("\n", " ")
    rows = _query(cur, "SELECT parameter, value FROM nls_database_parameters "
                       "WHERE parameter IN ('NLS_CHARACTERSET','NLS_NCHAR_CHARACTERSET')")
    for p, v in rows or []:
        db[p.lower()] = v
    rows = _query(cur, "SELECT log_mode, open_mode, TO_CHAR(created,'YYYY-MM-DD HH24:MI:SS'), "
                       "platform_name FROM v$database")
    if rows:
        db["log mode"], db["open mode"], db["created"], db["platform"] = rows[0]
    rows = _query(cur, "SELECT status, TO_CHAR(startup_time,'YYYY-MM-DD HH24:MI:SS') "
                       "FROM v$instance")
    if rows:
        db["instance status"], db["startup time"] = rows[0]
    print_kv(db)


def print_kv(items: dict) -> None:
    width = max(len(k) for k in items)
    for k, v in items.items():
        print(f"  {k:<{width}} : {v if v not in (None, '') else '-'}")


def list_schemas(cur: oracledb.Cursor, include_system: bool) -> None:
    where = "" if include_system else "WHERE u.oracle_maintained = 'N'"
    cur.execute(
        f"""
        SELECT u.username,
               TO_CHAR(u.created, 'YYYY-MM-DD'),
               (SELECT COUNT(*) FROM all_tables t WHERE t.owner = u.username) AS tables
          FROM all_users u
          {where}
         ORDER BY u.username
        """
    )
    print("\nSchemas:")
    print_table(["SCHEMA", "CREATED", "TABLES_VISIBLE"], cur.fetchall())


def list_tables(cur: oracledb.Cursor, schema: str | None) -> None:
    cur.execute(
        """
        SELECT t.owner, t.table_name, t.num_rows, t.tablespace_name
          FROM all_tables t
         WHERE t.owner = UPPER(NVL(:schema, SYS_CONTEXT('USERENV','CURRENT_SCHEMA')))
         ORDER BY t.table_name
        """,
        schema=schema,
    )
    rows = [(o, n, "" if r is None else r, ts or "") for o, n, r, ts in cur.fetchall()]
    print(f"\nTables ({schema.upper() if schema else 'current schema'}):")
    print_table(["OWNER", "TABLE_NAME", "NUM_ROWS(stats)", "TABLESPACE"], rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--schemas", action="store_true", help="list schemas")
    parser.add_argument(
        "--tables", nargs="?", const="", metavar="SCHEMA",
        help="list tables (optionally for SCHEMA; default: connected user)",
    )
    parser.add_argument(
        "--all-schemas", action="store_true",
        help="include Oracle-maintained schemas (SYS, SYSTEM, ...)",
    )
    args = parser.parse_args()

    try:
        with connect() as conn, conn.cursor() as cur:
            show_info(cur, conn)
            if args.schemas or args.all_schemas:
                list_schemas(cur, include_system=args.all_schemas)
            if args.tables is not None:
                list_tables(cur, args.tables or None)
    except oracledb.Error as e:
        print(f"FAIL {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
