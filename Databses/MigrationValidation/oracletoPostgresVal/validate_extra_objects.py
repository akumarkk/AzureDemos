#!/usr/bin/env python3
"""
Quickly list extra schema objects (views, indexes, constraints, sequences)
in PostgreSQL and/or Oracle using env.mapping + .env.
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
except ImportError:
    sys.exit("❌ psycopg not installed: pip install 'psycopg[binary]'")

try:
    from dotenv import load_dotenv
except ImportError:
    sys.exit("❌ python-dotenv not installed: pip install python-dotenv")

HERE = Path(__file__).parent


def load_config(env: str) -> dict:
    load_dotenv(HERE / ".env")
    parser = configparser.ConfigParser()
    parser.read(HERE / "env.mapping")

    if not parser.has_section(env):
        sys.exit(f"❌ Environment '{env}' not found in env.mapping")

    defaults = {"pg_port": "5432", "pg_sslmode": "prefer", "oracle_port": "1521"}
    cfg, missing = {}, []
    for key, env_var in parser[env].items():
        val = os.getenv(env_var)
        if val:
            cfg[key] = val
        elif key in defaults:
            cfg[key] = defaults[key]
        else:
            missing.append(f"   {env_var} ({key})")

    if missing:
        sys.exit("❌ Missing env vars:\n" + "\n".join(missing))
    return cfg


def get_pg_extra(cfg: dict, schema: str) -> dict[str, list[str]]:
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
        views = [
            r[0].lower()
            for r in conn.execute(
                """
                SELECT c.relname FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE LOWER(n.nspname) = LOWER(%s) AND c.relkind = 'v'
                ORDER BY c.relname
                """,
                (schema,),
            )
        ]
        indexes = [
            r[0].lower()
            for r in conn.execute(
                """
                SELECT ic.relname FROM pg_index i
                JOIN pg_class ic ON ic.oid = i.indexrelid
                JOIN pg_class tc ON tc.oid = i.indrelid
                JOIN pg_namespace n ON n.oid = tc.relnamespace
                WHERE LOWER(n.nspname) = LOWER(%s) AND tc.relkind IN ('r', 'p')
                ORDER BY ic.relname
                """,
                (schema,),
            )
        ]
        constraints = [
            f"{r[0].lower()} ({ {'p':'PK','u':'UK','f':'FK','c':'CK'}.get(r[1], r[1]) })"
            for r in conn.execute(
                """
                SELECT con.conname, con.contype FROM pg_constraint con
                JOIN pg_class rel ON rel.oid = con.conrelid
                JOIN pg_namespace n ON n.oid = con.connamespace
                WHERE LOWER(n.nspname) = LOWER(%s) AND con.contype IN ('p', 'u', 'f', 'c')
                ORDER BY con.conname
                """,
                (schema,),
            )
        ]
        sequences = [
            r[0].lower()
            for r in conn.execute(
                """
                SELECT sequencename FROM pg_sequences
                WHERE LOWER(schemaname) = LOWER(%s)
                ORDER BY sequencename
                """,
                (schema,),
            )
        ]
        result = {
            "views": views,
            "indexes": indexes,
            "constraints": constraints,
            "sequences": sequences,
        }
        # Option B: Counts + actual items per category
        for kind, items in result.items():
            print(f"\n=== {kind} ({len(items)}) ===")
            for item in items:
                print(f"  - {item}")

        return result
    finally:
        conn.close()


def get_oracle_extra(cfg: dict, schema: str) -> dict[str, list[str]]:
    dsn = oracledb.makedsn(cfg["oracle_host"], int(cfg["oracle_port"]), service_name=cfg["oracle_service_name"])
    conn = oracledb.connect(user=cfg["oracle_user"], password=cfg["oracle_password"], dsn=dsn)
    cur = conn.cursor()
    try:
        owner = schema.upper()
        cur.execute("SELECT view_name FROM all_views WHERE owner = :o ORDER BY view_name", o=owner)
        views = [r[0].lower() for r in cur]

        cur.execute(
            "SELECT index_name FROM all_indexes WHERE owner = :o AND index_name NOT LIKE 'SYS_IL%' ORDER BY index_name",
            o=owner,
        )
        indexes = [r[0].lower() for r in cur]

        tmap = {"P": "PK", "U": "UK", "R": "FK", "C": "CK"}
        cur.execute(
            """
            SELECT constraint_name, constraint_type FROM all_constraints
            WHERE owner = :o AND NOT (constraint_type = 'C' AND constraint_name LIKE 'SYS_C%')
            ORDER BY constraint_name
            """,
            o=owner,
        )
        constraints = [f"{r[0].lower()} ({tmap.get(r[1], r[1])})" for r in cur]

        cur.execute("SELECT sequence_name FROM all_sequences WHERE sequence_owner = :o ORDER BY sequence_name", o=owner)
        sequences = [r[0].lower() for r in cur]

        return {
            "views": views,
            "indexes": indexes,
            "constraints": constraints,
            "sequences": sequences,
        }
    finally:
        cur.close()
        conn.close()


def print_extra(title: str, schema: str, data: dict[str, list[str]], show_names: bool) -> None:
    print(f"\n=== {title} | Schema: {schema} ===")
    for kind, items in data.items():
        print(f"  {kind:<12}: {len(items)}")
        if show_names and items:
            print(f"    -> {', '.join(items)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Quickly list extra DB objects in PG and/or Oracle")
    ap.add_argument("--env", default="QA")
    ap.add_argument("--db", choices=["pg", "oracle", "both"], default="both")
    ap.add_argument("--pg-schema", default="rt_hnl_qa_stat_user")
    ap.add_argument("--oracle-schema")
    ap.add_argument("--names", action="store_true", help="Print full object name lists, not just counts")
    args = ap.parse_args()

    cfg = load_config(args.env.upper())
    ora_schema = (args.oracle_schema or cfg["oracle_user"]).upper()

    if args.db in ("pg", "both"):
        pg_data = get_pg_extra(cfg, args.pg_schema)
        print_extra(f"PostgreSQL ({cfg['pg_database']})", args.pg_schema, pg_data, args.names)

    if args.db in ("oracle", "both"):
        if args.db == "both":
            ans = input("\nSwitch VPN if needed, then query Oracle? (yes/no): ").strip().lower()
            if ans not in ("yes", "y"):
                print("Skipped Oracle.")
                return
        ora_data = get_oracle_extra(cfg, ora_schema)
        print_extra(f"Oracle ({cfg['oracle_service_name']})", ora_schema, ora_data, args.names)


if __name__ == "__main__":
    main()