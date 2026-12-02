#!/usr/bin/env python3
"""
Oracle 12c -> Oracle 19c Migration Validator

Connects to the source (12c) and target (19c) databases one after the other
(VPN-friendly), snapshots a schema from each, and compares:
  * tables, columns (type / length / precision / scale / nullability)
  * row counts (optionally ORA_HASH checksums with --checksum)
  * indexes, constraints, sequences, views, triggers, procedures/functions/packages
  * invalid objects on the target

Exit code 0 = all checks passed, 1 = differences found, 2 = config/connection error.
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
    sys.exit("oracledb not installed: pip install oracledb")

try:
    from dotenv import load_dotenv
except ImportError:
    sys.exit("python-dotenv not installed: pip install python-dotenv")

HERE = Path(__file__).parent

DEFAULTS = {"source_port": "1521", "target_port": "1521"}

PLSQL_TYPES = ("PROCEDURE", "FUNCTION", "PACKAGE", "PACKAGE BODY", "TYPE", "TYPE BODY")


def load_config(env: str) -> dict:
    load_dotenv(HERE / ".env")
    parser = configparser.ConfigParser()
    parser.read(HERE / "env.mapping")
    if not parser.has_section(env):
        sys.exit(f"Environment '{env}' not in env.mapping. Available: {', '.join(parser.sections())}")

    cfg, missing = {}, []
    for key, env_var in parser[env].items():
        value = os.getenv(env_var)
        if value:
            cfg[key] = value
        elif key in DEFAULTS:
            cfg[key] = DEFAULTS[key]
        else:
            missing.append(f"  {env_var} (for {key})")
    if missing:
        sys.exit("Missing environment variables:\n" + "\n".join(missing))
    return cfg


def connect(cfg: dict, side: str, retries: int, interactive: bool) -> oracledb.Connection:
    dsn = oracledb.makedsn(
        cfg[f"{side}_host"], int(cfg[f"{side}_port"]), service_name=cfg[f"{side}_service_name"]
    )
    attempt = 0
    while True:
        attempt += 1
        try:
            return oracledb.connect(
                user=cfg[f"{side}_user"], password=cfg[f"{side}_password"], dsn=dsn, tcp_connect_timeout=15
            )
        except oracledb.Error as e:
            print(f"  {side} connection failed (attempt {attempt}): {e}")
            if attempt > retries:
                sys.exit(2)
            if interactive:
                if input("  Retry? [y/N] ").strip().lower() != "y":
                    sys.exit(2)
            else:
                time.sleep(5)


def rows(conn, sql: str, **binds) -> list:
    cur = conn.cursor()
    try:
        cur.execute(sql, binds)
        return cur.fetchall()
    finally:
        cur.close()


def snapshot(conn: oracledb.Connection, schema: str, checksum: bool, tables_filter: set | None) -> dict:
    """Collect everything we compare for one database."""
    snap = {"version": conn.version}

    tables = {
        t: {"columns": {}, "count": None, "hash": None}
        for (t,) in rows(
            conn,
            "SELECT table_name FROM all_tables WHERE owner = :o AND dropped = 'NO' "
            "AND temporary = 'N' AND table_name NOT LIKE 'BIN$%' AND table_name NOT LIKE 'DR$%' "
            "AND table_name NOT LIKE 'MLOG$%' AND table_name NOT LIKE 'RUPD$%' "
            "ORDER BY table_name",
            o=schema,
        )
        if not tables_filter or t in tables_filter
    }

    for t, c, dt, dl, dp, ds, n in rows(
        conn,
        "SELECT table_name, column_name, data_type, char_length, data_precision, data_scale, nullable "
        "FROM all_tab_columns WHERE owner = :o AND hidden_column = 'NO' ORDER BY table_name, column_id",
        o=schema,
    ):
        if t in tables:
            tables[t]["columns"][c] = (dt, dl, dp, ds, n)

    for t, info in tables.items():
        info["count"] = rows(conn, f'SELECT COUNT(*) FROM "{schema}"."{t}"')[0][0]
        if checksum and info["columns"]:
            cols = " || '|' || ".join(f'"{c}"' for c in info["columns"])
            # Order-independent: sum of per-row hashes
            info["hash"] = rows(
                conn, f'SELECT NVL(SUM(ORA_HASH({cols})), 0) FROM "{schema}"."{t}"'
            )[0][0]
    snap["tables"] = tables

    snap["indexes"] = {
        i: (t, u, tuple(cols.split(",")))
        for i, t, u, cols in rows(
            conn,
            "SELECT i.index_name, i.table_name, i.uniqueness, "
            "LISTAGG(c.column_name, ',') WITHIN GROUP (ORDER BY c.column_position) "
            "FROM all_indexes i JOIN all_ind_columns c "
            "ON c.index_owner = i.owner AND c.index_name = i.index_name "
            "WHERE i.owner = :o AND i.index_name NOT LIKE 'SYS\\_%' ESCAPE '\\' "
            "GROUP BY i.index_name, i.table_name, i.uniqueness",
            o=schema,
        )
    }

    snap["constraints"] = {
        n: (t, ct, st)
        for n, t, ct, st in rows(
            conn,
            "SELECT constraint_name, table_name, constraint_type, status FROM all_constraints "
            "WHERE owner = :o AND constraint_name NOT LIKE 'BIN$%' AND constraint_name NOT LIKE 'SYS\\_C%' ESCAPE '\\'",
            o=schema,
        )
    }
    # System-named constraints differ between DBs; compare them by table/type/columns instead.
    snap["sys_constraints"] = sorted(
        rows(
            conn,
            "SELECT c.table_name, c.constraint_type, "
            "(SELECT LISTAGG(cc.column_name, ',') WITHIN GROUP (ORDER BY cc.position) "
            " FROM all_cons_columns cc WHERE cc.owner = c.owner AND cc.constraint_name = c.constraint_name) "
            "FROM all_constraints c WHERE c.owner = :o AND c.constraint_name LIKE 'SYS\\_C%' ESCAPE '\\' "
            "AND c.constraint_type IN ('P','U','R') ",
            o=schema,
        ),
        key=lambda r: tuple(str(x) for x in r),
    )

    snap["sequences"] = {
        s: (mn, mx, inc, cy)
        for s, mn, mx, inc, cy in rows(
            conn,
            "SELECT sequence_name, min_value, max_value, increment_by, cycle_flag "
            "FROM all_sequences WHERE sequence_owner = :o",
            o=schema,
        )
    }

    snap["views"] = {v for (v,) in rows(conn, "SELECT view_name FROM all_views WHERE owner = :o", o=schema)}
    snap["mviews"] = {v for (v,) in rows(conn, "SELECT mview_name FROM all_mviews WHERE owner = :o", o=schema)}
    snap["synonyms"] = {
        s: (to, tn)
        for s, to, tn in rows(
            conn,
            "SELECT synonym_name, table_owner, table_name FROM all_synonyms WHERE owner = :o",
            o=schema,
        )
    }
    snap["triggers"] = {
        t: (tbl, ev, st)
        for t, tbl, ev, st in rows(
            conn,
            "SELECT trigger_name, table_name, triggering_event, status FROM all_triggers WHERE owner = :o",
            o=schema,
        )
    }
    snap["plsql"] = {
        (n, t)
        for n, t in rows(
            conn,
            "SELECT object_name, object_type FROM all_objects WHERE owner = :o AND object_type IN "
            f"({','.join(repr(x) for x in PLSQL_TYPES)})",
            o=schema,
        )
    }
    snap["invalid"] = sorted(
        rows(
            conn,
            "SELECT object_name, object_type FROM all_objects WHERE owner = :o AND status = 'INVALID'",
            o=schema,
        )
    )
    return snap


class Report:
    def __init__(self):
        self.failures = 0

    def section(self, title: str, problems: list[str]):
        if problems:
            self.failures += len(problems)
            print(f"\n[FAIL] {title} ({len(problems)})")
            for p in problems[:200]:
                print(f"   - {p}")
            if len(problems) > 200:
                print(f"   ... {len(problems) - 200} more")
        else:
            print(f"[ OK ] {title}")


def diff_names(src, tgt, kind: str) -> list[str]:
    out = [f"{kind} missing on target: {n}" for n in sorted(map(str, set(src) - set(tgt)))]
    out += [f"{kind} extra on target: {n}" for n in sorted(map(str, set(tgt) - set(src)))]
    return out


def diff_values(src: dict, tgt: dict, kind: str) -> list[str]:
    return [
        f"{kind} {k}: source={src[k]} target={tgt[k]}" for k in sorted(set(src) & set(tgt)) if src[k] != tgt[k]
    ]


def compare(src: dict, tgt: dict, ignore_invalid_src: bool) -> int:
    r = Report()
    print(f"\nSource version: {src['version']}   Target version: {tgt['version']}")

    st, tt = src["tables"], tgt["tables"]
    r.section("Tables", diff_names(st, tt, "Table"))

    col_problems, count_problems, hash_problems = [], [], []
    for t in sorted(set(st) & set(tt)):
        sc, tc = st[t]["columns"], tt[t]["columns"]
        col_problems += [f"{t}.{p}" for p in diff_names(sc, tc, "column")]
        col_problems += [f"{t}.{p}" for p in diff_values(sc, tc, "column (type,len,prec,scale,nullable)")]
        if st[t]["count"] != tt[t]["count"]:
            count_problems.append(f"{t}: source={st[t]['count']} target={tt[t]['count']}")
        if st[t]["hash"] != tt[t]["hash"]:
            hash_problems.append(f"{t}: source={st[t]['hash']} target={tt[t]['hash']}")
    r.section("Columns", col_problems)
    r.section("Row counts", count_problems)
    if any(v["hash"] is not None for v in st.values()):
        r.section("Data checksums", hash_problems)

    r.section("Indexes", diff_names(src["indexes"], tgt["indexes"], "Index") + diff_values(src["indexes"], tgt["indexes"], "Index"))
    r.section(
        "Constraints",
        diff_names(src["constraints"], tgt["constraints"], "Constraint")
        + diff_values(src["constraints"], tgt["constraints"], "Constraint"),
    )
    r.section(
        "System-named constraints",
        diff_names(map(tuple, src["sys_constraints"]), map(tuple, tgt["sys_constraints"]), "Constraint"),
    )
    r.section("Sequences", diff_names(src["sequences"], tgt["sequences"], "Sequence") + diff_values(src["sequences"], tgt["sequences"], "Sequence"))
    r.section("Views", diff_names(src["views"], tgt["views"], "View"))
    r.section("Materialized views", diff_names(src["mviews"], tgt["mviews"], "MView"))
    r.section("Synonyms", diff_names(src["synonyms"], tgt["synonyms"], "Synonym") + diff_values(src["synonyms"], tgt["synonyms"], "Synonym"))
    r.section("Triggers", diff_names(src["triggers"], tgt["triggers"], "Trigger") + diff_values(src["triggers"], tgt["triggers"], "Trigger"))
    r.section("PL/SQL objects", diff_names(src["plsql"], tgt["plsql"], "Object"))

    src_invalid = set(map(tuple, src["invalid"]))
    new_invalid = [
        f"{n} ({t})" for n, t in tgt["invalid"] if ignore_invalid_src is False or (n, t) not in src_invalid
    ]
    r.section("Invalid objects on target", new_invalid)

    print(f"\n{'PASSED' if r.failures == 0 else 'FAILED'}: {r.failures} difference(s)")
    return 0 if r.failures == 0 else 1


def main():
    ap = argparse.ArgumentParser(description="Oracle 12c -> 19c migration validator")
    ap.add_argument("--env", default="QA", help="Section in env.mapping (default: QA)")
    ap.add_argument("--schema", help="Schema to compare (default: source user)")
    ap.add_argument("--target-schema", help="Target schema if different from --schema")
    ap.add_argument("--tables", help="Comma-separated table subset")
    ap.add_argument("--checksum", action="store_true", help="Also compare ORA_HASH data checksums (slow on big tables)")
    ap.add_argument("--ignore-preexisting-invalid", action="store_true", help="Ignore target invalid objects that were also invalid on source")
    ap.add_argument("--non-interactive", action="store_true", help="Auto-retry connections instead of prompting")
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    cfg = load_config(args.env)
    src_schema = (args.schema or cfg["source_user"]).upper()
    tgt_schema = (args.target_schema or args.schema or cfg["target_user"]).upper()
    subset = {t.strip().upper() for t in args.tables.split(",")} if args.tables else None
    interactive = not args.non_interactive

    print(f"Phase 1/2: source ({src_schema})")
    conn = connect(cfg, "source", args.retries, interactive)
    try:
        src = snapshot(conn, src_schema, args.checksum, subset)
    finally:
        conn.close()
    print(f"  {len(src['tables'])} tables captured")

    print(f"Phase 2/2: target ({tgt_schema})")
    conn = connect(cfg, "target", args.retries, interactive)
    try:
        tgt = snapshot(conn, tgt_schema, args.checksum, subset)
    finally:
        conn.close()
    print(f"  {len(tgt['tables'])} tables captured")

    sys.exit(compare(src, tgt, args.ignore_preexisting_invalid))


if __name__ == "__main__":
    main()
