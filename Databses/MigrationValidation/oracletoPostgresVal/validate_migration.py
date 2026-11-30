#!/usr/bin/env python3
"""
Oracle (12c) -> PostgreSQL Migration Validator (Phased / VPN-friendly)

Runs PostgreSQL discovery + row counts first, closes PG, then connects to
Oracle (with retry on failure after 'yes' or --non-interactive) for discovery
+ row counts, and compares everything at the end.
"""

import argparse
import configparser
import os
import sys
import time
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
    dsn = oracledb.makedsn(
        cfg["oracle_host"],
        int(cfg["oracle_port"]),
        service_name=cfg["oracle_service_name"],
    )
    return oracledb.connect(
        user=cfg["oracle_user"],
        password=cfg["oracle_password"],
        dsn=dsn,
    )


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
    Returns: {table_lower: {"name": real_name, "columns": set(col_lower)}}
    """
    cur = conn.cursor()

    cur.execute(
        "SELECT table_name FROM all_tables "
        "WHERE owner = :o AND dropped = 'NO' AND table_name NOT LIKE 'BIN$%' "
        "ORDER BY table_name",
        o=schema,
    )
    tables = {t.lower(): {"name": t, "columns": set()} for (t,) in cur}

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
    Returns: {table_lower: {"name": real_name, "columns": set(col_lower)}}
    """
    cur = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = %s AND table_type = 'BASE TABLE' "
        "ORDER BY table_name",
        (schema,),
    )
    tables = {t.lower(): {"name": t, "columns": set()} for (t,) in cur}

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


def collect_pg_data(
    cfg: dict,
    schema: str,
    wanted_tables: set[str] | None,
) -> tuple[dict, dict[str, int | None], dict[str, str]]:
    """
    Phase 1: Connect to PG, snapshot schema, count rows for target tables, and close.
    Returns: (pg_tables, pg_counts, pg_errors)
    """
    print("  📡 [Phase 1/2] Connecting to PostgreSQL...")
    pg = pg_connect(cfg)
    try:
        pg_ver = pg.info.server_version if pg.info else "PostgreSQL"
        print(f"  ✅ Connected to PostgreSQL: {pg_ver} | DB: {cfg['pg_database']} | Schema: {schema}")

        print("  📊 Analyzing PostgreSQL schema...")
        pg_tables = pg_snapshot(pg, schema)
        print(f"     Found {len(pg_tables)} table(s) in schema '{schema}'")

        target_names = sorted(wanted_tables) if wanted_tables is not None else sorted(pg_tables)
        pg_counts: dict[str, int | None] = {}
        pg_errors: dict[str, str] = {}

        for name in target_names:
            meta = pg_tables.get(name)
            if not meta:
                continue
            try:
                pg_counts[name] = pg_count(pg, schema, meta["name"])
            except Exception as e:
                pg_errors[name] = f"PG count error: {str(e)[:40]}"
                pg_counts[name] = None

        print(f"  🔢 Collected PG row counts for {len(pg_counts)} table(s)")
        return pg_tables, pg_counts, pg_errors
    finally:
        pg.close()
        print("  🔌 Disconnected from PostgreSQL\n")


def _run_oracle_collection_once(
    cfg: dict,
    schema: str,
    wanted_tables: set[str] | None,
) -> tuple[dict, dict[str, int | None], dict[str, str]]:
    """Single attempt to connect to Oracle, snapshot schema, count rows, and close."""
    print("  📡 Connecting to Oracle Database...")
    ora = oracle_connect(cfg)
    try:
        ora_ver = ora.version.split("\n")[0] if hasattr(ora, "version") else "Oracle 12c+"
        print(f"  ✅ Connected to Oracle: {ora_ver}")

        print("  📊 Analyzing Oracle schema...")
        ora_tables = oracle_snapshot(ora, schema)
        print(f"     Found {len(ora_tables)} table(s) in schema '{schema}'")

        target_names = sorted(wanted_tables) if wanted_tables is not None else sorted(ora_tables)
        ora_counts: dict[str, int | None] = {}
        ora_errors: dict[str, str] = {}

        for name in target_names:
            meta = ora_tables.get(name)
            if not meta:
                continue
            try:
                ora_counts[name] = oracle_count(ora, schema, meta["name"])
            except Exception as e:
                ora_errors[name] = f"Oracle count error: {str(e)[:40]}"
                ora_counts[name] = None

        print(f"  🔢 Collected Oracle row counts for {len(ora_counts)} table(s)")
        return ora_tables, ora_counts, ora_errors
    finally:
        ora.close()
        print("  🔌 Disconnected from Oracle\n")


def collect_oracle_data(
    cfg: dict,
    schema: str,
    wanted_tables: set[str] | None,
    non_interactive: bool,
    max_retries: int,
    retry_delay: float,
) -> tuple[dict, dict[str, int | None], dict[str, str]] | None:
    """
    Phase 2: Optionally prompt (e.g. to switch VPN), connect to Oracle,
    snapshot schema, count rows, and close. Retries automatically after 'yes'
    or in --non-interactive mode, and offers manual retry if retries are exhausted.
    Returns None if skipped or aborted by user.
    """
    print("  ⏳ [Phase 2/2] Ready for Oracle Database")
    print(f"     Host: {cfg['oracle_host']}:{cfg['oracle_port']}")
    print(f"     Service: {cfg['oracle_service_name']}")
    print(f"     Schema: {schema}")

    if not non_interactive:
        response = input("\n  🔗 Switch VPN if needed, then connect to Oracle? (yes/no): ").strip().lower()
        if response not in ("yes", "y"):
            print("  ⏭️  Skipping Oracle connection\n")
            return None

    while True:
        attempt = 0
        while True:
            attempt += 1
            try:
                return _run_oracle_collection_once(cfg, schema, wanted_tables)
            except Exception as e:
                print(f"  ❌ Oracle attempt {attempt} failed: {e}")
                if attempt > max_retries:
                    break
                sleep_for = retry_delay * attempt
                print(f"  🔁 Retrying in {sleep_for:.1f}s (retry {attempt}/{max_retries})...")
                time.sleep(sleep_for)

        if non_interactive:
            sys.exit("❌ Oracle collection failed after exhausting retries.")

        retry_prompt = input("\n  🔄 Retries exhausted. Retry again? (yes/no): ").strip().lower()
        if retry_prompt not in ("yes", "y"):
            print("  ⏭️  Aborting Oracle collection\n")
            return None


def format_row(label: str, o_rows: int | None, p_rows: int | None, status: str) -> str:
    """Format a table row for output."""
    o_str = "-" if o_rows is None else str(o_rows)
    p_str = "-" if p_rows is None else str(p_rows)
    return f"{label:<40} {o_str:>12} {p_str:>12}  {status}"


def compare_and_report(
    ora_data: tuple[dict, dict[str, int | None], dict[str, str]],
    pg_data: tuple[dict, dict[str, int | None], dict[str, str]],
    wanted_tables: set[str] | None,
    show_columns: bool,
) -> int:
    """
    Phase 3: Compare offline snapshots & row counts. Returns number of failures.
    """
    ora_tables, ora_counts, ora_errors = ora_data
    pg_tables, pg_counts, pg_errors = pg_data

    all_names = sorted(set(ora_tables) | set(pg_tables))
    if wanted_tables is not None:
        names = [n for n in all_names if n in wanted_tables]
        missing_tables = wanted_tables - set(names)
        if missing_tables:
            print(f"  ⚠️  Tables not found on either side: {', '.join(sorted(missing_tables))}\n")
    else:
        names = all_names

    print("  " + "=" * 96)
    print(f"  {'TABLE':<40} {'ORACLE_ROWS':>12} {'PG_ROWS':>12}  STATUS")
    print("  " + "=" * 96)

    failures = 0
    for name in names:
        o = ora_tables.get(name)
        p = pg_tables.get(name)

        o_rows = ora_counts.get(name)
        p_rows = pg_counts.get(name)
        issues: list[str] = []

        if not o:
            issues.append("missing in Oracle")
        elif name in ora_errors:
            issues.append(ora_errors[name])

        if not p:
            issues.append("missing in PostgreSQL")
        elif name in pg_errors:
            issues.append(pg_errors[name])

        if o and p and (name not in ora_errors) and (name not in pg_errors):
            if o_rows != p_rows:
                issues.append(f"row count mismatch ({o_rows} vs {p_rows})")

            if show_columns:
                only_ora = o["columns"] - p["columns"]
                only_pg = p["columns"] - o["columns"]
                if only_ora:
                    issues.append(f"cols in Oracle only: {', '.join(sorted(only_ora))}")
                if only_pg:
                    issues.append(f"cols in PG only: {', '.join(sorted(only_pg))}")

        if issues:
            status = "❌ FAIL - " + "; ".join(issues)
            failures += 1
        else:
            status = "✅ OK"

        print("  " + format_row(name, o_rows, p_rows, status))

    print("  " + "=" * 96)
    passed = len(names) - failures
    total = len(names)
    print(f"  📋 Summary: {total} table(s) | {passed} ✅  | {failures} ❌")
    print("=" * 100 + "\n")
    return failures


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Validate Oracle -> PostgreSQL migration (phased for VPN switching)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python validate_phased.py                              # QA, default schemas
  python validate_phased.py --env DEV
  python validate_phased.py --oracle-schema HR --pg-schema hr
  python validate_phased.py --tables EMPLOYEES DEPARTMENTS
  python validate_phased.py --show-columns
  python validate_phased.py --non-interactive --retries 5
        """,
    )
    ap.add_argument("--env", default="QA", help="Environment (default: QA)")
    ap.add_argument("--oracle-schema", help="Oracle owner (default: Oracle login user)")
    ap.add_argument("--pg-schema", default="public", help="PG schema (default: public)")
    ap.add_argument("--tables", nargs="*", help="Only validate these tables")
    ap.add_argument("--show-columns", action="store_true", help="Show column differences")
    ap.add_argument(
        "--non-interactive",
        action="store_true",
        help="Connect to Oracle immediately without waiting for VPN prompt",
    )
    ap.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Automatic retry attempts after 'yes' if Oracle step fails (default: 3)",
    )
    ap.add_argument(
        "--retry-delay",
        type=float,
        default=2.0,
        help="Base backoff delay in seconds between retries (default: 2.0)",
    )
    args = ap.parse_args()

    print("\n" + "=" * 100)
    print("  🔄 Oracle → PostgreSQL Migration Validator (Phased)")
    print("=" * 100 + "\n")

    cfg = load_config(args.env.upper())
    ora_schema = (args.oracle_schema or cfg["oracle_user"]).upper()
    wanted_tables = {t.lower() for t in args.tables} if args.tables else None

    # 1. Complete all PostgreSQL work first, then close connection
    pg_data = collect_pg_data(cfg, args.pg_schema, wanted_tables)

    # 2. Switch VPN if needed, complete all Oracle work (with retries), then close connection
    ora_data = collect_oracle_data(
        cfg,
        ora_schema,
        wanted_tables,
        args.non_interactive,
        max_retries=max(0, args.retries),
        retry_delay=max(0.0, args.retry_delay),
    )
    if ora_data is None:
        sys.exit(0)

    # 3. Compare in memory without any open DB connections
    failures = compare_and_report(ora_data, pg_data, wanted_tables, args.show_columns)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()