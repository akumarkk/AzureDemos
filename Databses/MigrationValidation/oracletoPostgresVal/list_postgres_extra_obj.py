#!/usr/bin/env python3
"""
Quickly list extra schema objects (constraints, indexes, views, sequences)
in PostgreSQL using env.mapping + .env.
"""

import argparse
import configparser
import os
import sys
from pathlib import Path

try:
    import psycopg
except ImportError:
    sys.exit("❌ psycopg not installed: pip install 'psycopg[binary]'")

try:
    from dotenv import load_dotenv
except ImportError:
    sys.exit("❌ python-dotenv not installed: pip install python-dotenv")

HERE = Path(__file__).parent


def load_pg_config(env: str) -> dict:
    load_dotenv(HERE / ".env")
    parser = configparser.ConfigParser()
    parser.read(HERE / "env.mapping")

    if not parser.has_section(env):
        available = ", ".join(parser.sections())
        sys.exit(f"❌ Environment '{env}' not found in env.mapping\n   Available: {available}")

    defaults = {"pg_port": "5432", "pg_sslmode": "prefer"}
    required = ["pg_host", "pg_database", "pg_user", "pg_password"]

    cfg, missing = {}, []
    for key, env_var in parser[env].items():
        if not key.startswith("pg_"):
            continue
        val = os.getenv(env_var)
        if val:
            cfg[key] = val
        elif key in defaults:
            cfg[key] = defaults[key]
        else:
            missing.append(f"   {env_var} ({key})")

    for req in required:
        if req not in cfg:
            missing.append(f"   {req} (not mapped in [{env}])")

    if missing:
        sys.exit("❌ Missing PostgreSQL config:\n" + "\n".join(missing))

    return cfg


def fetch_pg_objects(cfg: dict, schema: str) -> dict[str, list[tuple]]:
    conn = psycopg.connect(
        host=cfg["pg_host"],
        port=int(cfg.get("pg_port", 5432)),
        dbname=cfg["pg_database"],
        user=cfg["pg_user"],
        password=cfg["pg_password"],
        sslmode=cfg.get("pg_sslmode", "prefer"),
        connect_timeout=15,
    )
    try:
        constraints = conn.execute(
            """
            SELECT
                rel.relname AS table_name,
                con.conname AS constraint_name,
                CASE con.contype
                    WHEN 'p' THEN 'PRIMARY KEY'
                    WHEN 'u' THEN 'UNIQUE'
                    WHEN 'f' THEN 'FOREIGN KEY'
                    WHEN 'c' THEN 'CHECK'
                    ELSE con.contype::text
                END AS constraint_type
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace n ON n.oid = con.connamespace
            WHERE LOWER(n.nspname) = LOWER(%s)
              AND con.contype IN ('p', 'u', 'f', 'c')
            ORDER BY rel.relname, con.conname
            """,
            (schema,),
        ).fetchall()

        indexes = conn.execute(
            """
            SELECT
                tc.relname AS table_name,
                ic.relname AS index_name,
                i.indisunique AS is_unique,
                i.indisprimary AS is_primary
            FROM pg_index i
            JOIN pg_class ic ON ic.oid = i.indexrelid
            JOIN pg_class tc ON tc.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = tc.relnamespace
            WHERE LOWER(n.nspname) = LOWER(%s)
              AND tc.relkind IN ('r', 'p')
            ORDER BY tc.relname, ic.relname
            """,
            (schema,),
        ).fetchall()

        views = conn.execute(
            """
            SELECT c.relname
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE LOWER(n.nspname) = LOWER(%s)
              AND c.relkind = 'v'
            ORDER BY c.relname
            """,
            (schema,),
        ).fetchall()

        sequences = conn.execute(
            """
            SELECT sequencename
            FROM pg_sequences
            WHERE LOWER(schemaname) = LOWER(%s)
            ORDER BY sequencename
            """,
            (schema,),
        ).fetchall()

        return {
            "constraints": constraints,
            "indexes": indexes,
            "views": views,
            "sequences": sequences,
        }
    finally:
        conn.close()


def print_report(dbname: str, schema: str, data: dict[str, list[tuple]], show_details: bool) -> None:
    print(f"\n=== PostgreSQL ({dbname}) | Schema: {schema} ===")
    for kind, rows in data.items():
        print(f"  {kind:<12}: {len(rows)}")

    if not show_details:
        return

    print("\n--- Constraints ---")
    for tbl, cname, ctype in data["constraints"]:
        print(f"  {tbl}.{cname} [{ctype}]")

    print("\n--- Indexes ---")
    for tbl, iname, is_uniq, is_pk in data["indexes"]:
        flags = []
        if is_pk:
            flags.append("PK")
        if is_uniq:
            flags.append("UNIQUE")
        suffix = f" ({', '.join(flags)})" if flags else ""
        print(f"  {tbl}.{iname}{suffix}")

    if data["views"]:
        print("\n--- Views ---")
        for (vname,) in data["views"]:
            print(f"  {vname}")

    if data["sequences"]:
        print("\n--- Sequences ---")
        for (sname,) in data["sequences"]:
            print(f"  {sname}")


def main() -> None:
    ap = argparse.ArgumentParser(description="List PostgreSQL schema constraints, indexes, views, and sequences")
    ap.add_argument("--env", default="QA", help="Environment section in env.mapping (default: QA)")
    ap.add_argument("--schema", default="rt_hnl_qa_stat_user", help="PostgreSQL schema name")
    ap.add_argument("--details", action="store_true", help="Print individual object names and types")
    args = ap.parse_args()

    cfg = load_pg_config(args.env.upper())
    data = fetch_pg_objects(cfg, args.schema)
    print_report(cfg["pg_database"], args.schema, data, args.details)


if __name__ == "__main__":
    main()