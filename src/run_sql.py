"""Run the SQL files in order with DuckDB and print the paid campaign table."""

from __future__ import annotations

from pathlib import Path

import duckdb

from build_learnloop_outputs import project_root


def run_sql(con: duckdb.DuckDBPyConnection, root: Path) -> duckdb.DuckDBPyConnection:
    """Run sql/00 to sql/04. The result of the last query is the paid campaign summary."""
    con.execute(f"SET file_search_path = '{root.as_posix()}'")
    for path in sorted((root / "sql").glob("*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
    return con


def main() -> None:
    root = project_root()
    with duckdb.connect(str(root / "learnloop.duckdb")) as con:
        summary = run_sql(con, root).df()
        rows = con.execute("SELECT COUNT(*) FROM mart_campaign_day").fetchone()[0]

    print(summary[["campaign_name", "spend_inr", "leads", "enrolments", "roas"]].round(2).to_string(index=False))
    print(f"Mart rows: {rows:,}")
    print(f"Paid leads: {int(summary['leads'].sum()):,}")
    print(f"Paid attributed enrolments: {int(summary['enrolments'].sum()):,}")
    print(f"Paid ROAS: {summary['revenue_inr'].sum() / summary['spend_inr'].sum():.2f}x")


if __name__ == "__main__":
    main()
