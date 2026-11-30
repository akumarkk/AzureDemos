import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_connection(dbname: str | None = None) -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ["PGHOST"],
        port=os.environ.get("PGPORT", "5432"),
        dbname=dbname or os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        sslmode=os.environ.get("PGSSLMODE", "prefer"),
        connect_timeout=15,
    )


LIST_DATABASES_SQL = """
SELECT datname FROM pg_database
WHERE NOT datistemplate AND datallowconn
ORDER BY datname
"""

LIST_TABLES_SQL = """
SELECT n.nspname                                   AS schema,
       c.relname                                   AS table_name,
       pg_get_userbyid(c.relowner)                 AS owner,
       GREATEST(c.reltuples, 0)::bigint            AS est_rows,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg_toast%'
ORDER BY n.nspname, c.relname
"""


def list_all_tables() -> None:
    with get_connection() as conn:
        databases = [row[0] for row in conn.execute(LIST_DATABASES_SQL)]

    grand_total = 0
    for db in databases:
        try:
            with get_connection(db) as conn:
                rows = conn.execute(LIST_TABLES_SQL).fetchall()
        except psycopg.Error as exc:
            print(f"\n[{db}] ERROR: {str(exc).splitlines()[0]}")
            continue

        grand_total += len(rows)
        print(f"\n[{db}] {len(rows)} table(s)")
        if not rows:
            continue
        print(f"  {'SCHEMA':<25} {'TABLE':<40} {'OWNER':<25} {'EST_ROWS':>12} {'SIZE':>10}")
        for schema, table, owner, est_rows, size in rows:
            print(f"  {schema:<25} {table:<40} {owner:<25} {est_rows:>12} {size:>10}")

    print(f"\nTotal: {grand_total} table(s) across {len(databases)} database(s)")


def main() -> None:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT version(), current_database(), current_user")
        version, db, user = cur.fetchone()
        print(f"Connected to '{db}' as '{user}'")
        print(version)

    list_all_tables()


if __name__ == "__main__":
    main()
