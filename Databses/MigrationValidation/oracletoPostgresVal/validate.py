#!/usr/bin/env python3
"""
Oracle (12c) -> PostgreSQL Migration Validator

Compares schema and row counts between Oracle and PostgreSQL databases.
Tables are matched case-insensitively (Oracle=UPPER, PG=lower).

Usage:
  python validate.py                              # QA env, default schemas
  python validate.py --env DEV
  python validate.py --oracle-schema MY_SCHEMA --pg-schema my_schema
  python validate.py --tables EMP DEPT            # Only these tables
  python validate.py --show-columns               # Include column details
"""

import argparse
import configparser
import os
import sys
from pathlib import Path

try:
    import oracledb
except ImportError:
    sys.exit("❌ oracledb not installed: pip install oracledb")

try:
    import psycopg
    from psycopg import sql
except ImportError:
    sys.exit("❌ psycopg not installed: pip install 'psycopg[binary]'")

try:
    from dotenv import load_dotenv
except ImportError:
    sys.exit("❌ python-dotenv not installed: pip install python-dotenv")

HERE = Path(__file__).parent


def load_config(env: str) -> dict:
    """Load configuration from env.mapping and .env file."""
    load_dotenv(HERE / ".env")
    
    parser = configparser.ConfigParser()
    parser.read(HERE / "env.mapping")
    
    if not parser.has_section(env):
        available = ", ".join(parser.sections())
        sys.exit(f"❌ Environment '{env}' not found in env.mapping\n   Available: {available}")
    
    # Optional keys that have defaults
    defaults = {
        "pg_port": "5432",
        "pg_sslmode": "prefer",
        "oracle_port": "1521",
    }
    
    cfg, missing = {}, []
    for key, env_var in parser[env].items():
        value = os.getenv(env_var)
        if value:
            cfg[key] = value
        elif key in defaults:
            cfg[key] = defaults[key]
        else:
            missing.append(f"   {env_var} (for {key})")
    
    if missing:
        sys.exit("❌ Missing environment variables:\n" + "\n".join(missing))
    
    return cfg


def oracle_connect(cfg: dict) -> oracledb.Connection:
    """Connect to Oracle database."""
    try:
        dsn = oracledb.makedsn(
            cfg["oracle_host"],
            int(cfg["oracle_port"]),
            service_name=cfg["oracle_service_name"]
        )
        return oracledb.connect(
            user=cfg["oracle_user"],
            password=cfg["oracle_password"],
            dsn=dsn
        )
    except oracledb.Error as e:
        sys.exit(f"❌ Oracle connection failed: {e}")


def pg_connect(cfg: dict) -> psycopg.Connection:
    """Connect to PostgreSQL database."""
    try:
        return psycopg.connect(
            host=cfg["pg_host"],
            port=int(cfg.get("pg_port", 5432)),
            dbname=cfg["pg_database"],
            user=cfg["pg_user"],
            password=cfg["pg_password"],
            sslmode=cfg.get("pg_sslmode", "prefer"),
            connect_timeout=15,
        )
    except psycopg.Error as e:
        sys.exit(f"❌ PostgreSQL connection failed: {e}")


def oracle_snapshot(conn: oracledb.Connection, schema: str) -> dict:
    """
    Get table and column info from Oracle.
    Returns: {table_lower: {"name": real_name, "columns": {col_lower}}}
    """
    cur = conn.cursor()
    
    # Get tables
    cur.execute(
        "SELECT table_name FROM all_tables "
        "WHERE owner = :o AND dropped = 'NO' AND table_name NOT LIKE 'BIN$%' "
        "ORDER BY table_name",
        o=schema,
    )
    tables = {t.lower(): {"name": t, "columns": set()} for (t,) in cur}
    
    # Get columns
    cur.execute(
        "SELECT table_name, column_name FROM all_tab_columns "
        "WHERE owner = :o ORDER BY table_name, column_id",
        o=schema,
    )
    for t, c in cur:
        t_lower = t.lower()
        if t_lower in tables:
            tables[t_lower]["columns"].add(c.lower())
    
    cur.close()
    return tables


def pg_snapshot(conn: psycopg.Connection, schema: str) -> dict:
    """
    Get table and column info from PostgreSQL.
    Returns: {table_lower: {"name": real_name, "columns": {col_lower}}}
    """
    # Get tables
    cur = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = %s AND table_type = 'BASE TABLE' "
        "ORDER BY table_name",
        (schema,),
    )
    tables = {t.lower(): {"name": t, "columns": set()} for (t,) in cur}
    
    # Get columns
    cur = conn.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = %s ORDER BY table_name, ordinal_position",
        (schema,),
    )
    for t, c in cur:
        t_lower = t.lower()
        if t_lower in tables:
            tables[t_lower]["columns"].add(c.lower())
    
    return tables


def oracle_count(conn: oracledb.Connection, schema: str, table: str) -> int:
    """Get row count from Oracle table."""
    cur = conn.cursor()
    cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
    result = cur.fetchone()[0]
    cur.close()
    return result


def pg_count(conn: psycopg.Connection, schema: str, table: str) -> int:
    """Get row count from PostgreSQL table."""
    query = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(schema, table))
    return conn.execute(query).fetchone()[0]


def format_row(label: str, o_rows: int | None, p_rows: int | None, status: str) -> str:
    """Format a table row for output."""
    o_str = "-" if o_rows is None else str(o_rows)
    p_str = "-" if p_rows is None else str(p_rows)
    return f"{label:<40} {o_str:>12} {p_str:>12}  {status}"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Validate Oracle -> PostgreSQL migration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python validate.py                              # QA, default schemas
  python validate.py --env DEV
  python validate.py --oracle-schema HR --pg-schema hr
  python validate.py --tables EMPLOYEES DEPARTMENTS
  python validate.py --show-columns
        """
    )
    ap.add_argument("--env", default="QA", help="Environment (default: QA)")
    ap.add_argument("--oracle-schema", help="Oracle owner (default: Oracle login user)")
    ap.add_argument("--pg-schema", default="public", help="PG schema (default: public)")
    ap.add_argument("--tables", nargs="*", help="Only validate these tables")
    ap.add_argument("--show-columns", action="store_true", help="Show column differences")
    args = ap.parse_args()

    print("\n" + "=" * 100)
    print("  🔄 Oracle → PostgreSQL Migration Validator")
    print("=" * 100 + "\n")

    cfg = load_config(args.env.upper())
    ora_schema = (args.oracle_schema or cfg["oracle_user"]).upper()

    # Connect to PostgreSQL first
    print("  📡 Connecting to PostgreSQL...")
    try:
        pg = pg_connect(cfg)
        pg_ver = pg.info.server_version if pg.info else "PostgreSQL"
        print(f"  ✅ Connected to PostgreSQL: {pg_ver} | Database: {cfg['pg_database']} | Schema: {args.pg_schema}\n")
    except Exception as e:
        sys.exit(f"❌ PostgreSQL connection failed: {e}")

    # Prompt for Oracle connection
    print("  ⏳ Ready to connect to Oracle Database")
    print(f"     Host: {cfg['oracle_host']}:{cfg['oracle_port']}")
    print(f"     Service: {cfg['oracle_service_name']}")
    print(f"     Schema: {ora_schema}")
    
    response = input("\n  🔗 Connect to Oracle? (yes/no): ").strip().lower()
    if response not in ('yes', 'y'):
        print("  ⏭️  Skipping Oracle connection")
        pg.close()
        sys.exit(0)

    print("  📡 Connecting to Oracle Database...")
    try:
        ora = oracle_connect(cfg)
        ora_ver = ora.version.split("\n")[0] if hasattr(ora, 'version') else "Oracle 12c+"
        print(f"  ✅ Connected to Oracle: {ora_ver}\n")
    except Exception as e:
        pg.close()
        sys.exit(f"❌ Oracle connection failed: {e}")

    try:
        # Get snapshots
        print("  📊 Analyzing Oracle schema...")
        ora_tables = oracle_snapshot(ora, ora_schema)
        print(f"     Found {len(ora_tables)} table(s)")
        
        print("  📊 Analyzing PostgreSQL schema...")
        pg_tables = pg_snapshot(pg, args.pg_schema)
        print(f"     Found {len(pg_tables)} table(s)\n")

        # Determine which tables to check
        all_names = sorted(set(ora_tables) | set(pg_tables))
        if args.tables:
            wanted = {t.lower() for t in args.tables}
            names = [n for n in all_names if n in wanted]
            missing_tables = wanted - set(names)
            if missing_tables:
                print(f"  ⚠️  Tables not found on either side: {', '.join(sorted(missing_tables))}\n")
        else:
            names = all_names

        # Validation loop
        print("  " + "=" * 96)
        print(f"  {'TABLE':<40} {'ORACLE_ROWS':>12} {'PG_ROWS':>12}  STATUS")
        print("  " + "=" * 96)

        failures = 0
        for name in names:
            o = ora_tables.get(name)
            p = pg_tables.get(name)

            # Try to get row counts
            o_rows = None
            p_rows = None
            issues = []

            if not o:
                issues.append("missing in Oracle")
            else:
                try:
                    o_rows = oracle_count(ora, ora_schema, o["name"])
                except Exception as e:
                    issues.append(f"Oracle count error: {str(e)[:30]}")
                    o_rows = None

            if not p:
                issues.append("missing in PostgreSQL")
            else:
                try:
                    p_rows = pg_count(pg, args.pg_schema, p["name"])
                except Exception as e:
                    issues.append(f"PG count error: {str(e)[:30]}")
                    p_rows = None

            # Check data consistency
            if o and p:
                if o_rows != p_rows:
                    issues.append(f"row count mismatch ({o_rows} vs {p_rows})")
                
                if args.show_columns:
                    only_ora = o["columns"] - p["columns"]
                    only_pg = p["columns"] - o["columns"]
                    if only_ora:
                        issues.append(f"cols in Oracle only: {', '.join(sorted(only_ora))}")
                    if only_pg:
                        issues.append(f"cols in PG only: {', '.join(sorted(only_pg))}")

            # Format status
            if issues:
                status = "❌ FAIL - " + "; ".join(issues)
                failures += 1
            else:
                status = "✅ OK"

            print("  " + format_row(name, o_rows, p_rows, status))

        # Summary
        print("  " + "=" * 96)
        passed = len(names) - failures
        total = len(names)
        summary = f"  📋 Summary: {total} table(s) | {passed} ✅  | {failures} ❌"
        print(summary)
        print("=" * 100 + "\n")

        sys.exit(1 if failures else 0)

    finally:
        ora.close()
        pg.close()


if __name__ == "__main__":
    main()