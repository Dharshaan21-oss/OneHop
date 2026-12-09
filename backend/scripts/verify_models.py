"""Compares every SQLAlchemy model with the REAL database, table by table. Read-only.

Run:  python -m scripts.verify_models
Checks per table: columns present, SQL type, NULL / NOT NULL, primary key, foreign keys (target + ON DELETE),
unique columns, and whether the database has a default where the model assumes one.
Exit code 1 if anything differs. Columns marked deferred (optional metadata added by a later, approved migration)
are reported as 'optional' and do not fail the check when the database does not have them yet.
"""
import sys

from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

from app.database import models  # noqa: F401
from app.database.base import Base
from app.database.connection import engine

D = postgresql.dialect()
EXPECTED_TABLES = 17


def norm(t) -> str:
    s = t.compile(dialect=D).upper().replace("TIMESTAMP WITH TIME ZONE", "TIMESTAMPTZ").replace("CHARACTER VARYING", "VARCHAR")
    return s.replace("DOUBLE PRECISION", "FLOAT")


def main() -> int:
    insp = inspect(engine)
    db_tables = {t for t in insp.get_table_names() if t != "alembic_version"}
    problems: list[str] = []
    rows = []
    model_tables = Base.metadata.tables
    for name in sorted(set(model_tables) | db_tables):
        if name not in db_tables:
            rows.append((name, "MODEL ONLY", "table missing in database"))
            problems.append(f"{name}: not in database")
            continue
        if name not in model_tables:
            rows.append((name, "DB ONLY", "no model (unused table)"))
            problems.append(f"{name}: no model")
            continue
        t, issues, optional = model_tables[name], [], []
        dbcols = {c["name"]: c for c in insp.get_columns(name)}
        pk_db = set(insp.get_pk_constraint(name)["constrained_columns"])
        fks = {(tuple(f["constrained_columns"]), f["referred_table"], f["options"].get("ondelete")) for f in insp.get_foreign_keys(name)}
        uniq = {tuple(u["column_names"]) for u in insp.get_unique_constraints(name)} | {tuple(i["column_names"]) for i in insp.get_indexes(name) if i["unique"] and not i.get("dialect_options", {}).get("postgresql_where")}
        for c in t.columns:
            d = dbcols.get(c.name)
            if d is None:
                (optional if c.info.get("optional") else issues).append(f"column {c.name} missing in DB")
                continue
            if norm(c.type) != norm(d["type"]):
                issues.append(f"{c.name}: type model={norm(c.type)} db={norm(d['type'])}")
            if bool(c.nullable) != bool(d["nullable"]):
                issues.append(f"{c.name}: nullable model={c.nullable} db={d['nullable']}")
            if c.primary_key != (c.name in pk_db):
                issues.append(f"{c.name}: primary key mismatch")
            for fk in c.foreign_keys:
                want = ((c.name,), fk.column.table.name, (fk.ondelete or None))
                if want not in fks and not any(f[0] == (c.name,) and f[1] == want[1] for f in fks):
                    issues.append(f"{c.name}: FK to {fk.column.table.name} missing")
                elif want not in fks:
                    got = next(f for f in fks if f[0] == (c.name,))
                    issues.append(f"{c.name}: ON DELETE model={want[2]} db={got[2]}")
            if c.unique and (c.name,) not in uniq:
                issues.append(f"{c.name}: UNIQUE missing in DB")
            if c.server_default is not None and d["default"] is None and not c.info.get("optional"):
                issues.append(f"{c.name}: model assumes a DB default but DB has none")
        extra = set(dbcols) - {c.name for c in t.columns}
        if extra:
            issues.append("DB columns not in model: " + ", ".join(sorted(extra)))
        status = "OK" if not issues else "MISMATCH"
        note = f"{len(t.columns)} columns, {len(t.foreign_keys)} FKs" + (f"; optional not yet in DB: {', '.join(optional)}" if optional else "")
        rows.append((name, status, "; ".join(issues) if issues else note))
        problems += [f"{name}: {i}" for i in issues]
    w = max(len(r[0]) for r in rows)
    for n, s, note in rows:
        print(f"{n:<{w}}  {s:<10} {note}")
    count = len([r for r in rows if r[1] in ("OK", "MISMATCH")])
    print(f"\n{count} tables compared (expected {EXPECTED_TABLES}); {len(problems)} problem(s). Database: {engine.url.render_as_string(hide_password=True)}")
    return 1 if problems or count != EXPECTED_TABLES else 0


if __name__ == "__main__":
    sys.exit(main())
