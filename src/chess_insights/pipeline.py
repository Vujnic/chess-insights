import argparse
import time
from pathlib import Path

import psycopg

from chess_insights import analyze, board_features, charts, fetch, load, report
from chess_insights.config import USERNAME
from chess_insights.db import CONNECTION, run_sql_file

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"

def step_schema():
    run_sql_file(SQL_DIR / "schema.sql")

def step_fetch():
    fetch.download_all(USERNAME)

def step_load():
    load.main()

def step_analyze():
    analyze.main()

def step_board():
    board_features.main()

def step_views():
    run_sql_file(SQL_DIR / "views.sql")

def step_report():
    report.main()

def step_charts():
    charts.main()

STEPS = {
    "schema": step_schema,
    "fetch": step_fetch,
    "load": step_load,
    "analyze": step_analyze,
    "board": step_board,
    "views": step_views,
    "report": step_report,
    "charts": step_charts,
}


def check_database():
    try:
        psycopg.connect(CONNECTION).close()
    except psycopg.OperationalError:
        raise SystemExit("Database unavailable. Run: docker compose up -d")

def parse_names(text):
    return [name.strip() for name in text.split(",") if name.strip()]

def main():
    parser = argparse.ArgumentParser(description="Runs the whole chess-insights pipeline.")
    parser.add_argument("--only", type=parse_names, help="only these steps, e.g. analyze,views")
    parser.add_argument("--skip", type=parse_names, default=[], help="skip these steps, e.g. fetch")
    args = parser.parse_args()

    selected = set(args.only) if args.only else set(STEPS)
    selected -= set(args.skip)

    unknown = (set(args.only or []) | set(args.skip)) - set(STEPS)
    if unknown:
        raise SystemExit(f"Unknown steps: {sorted(unknown)}. Available: {list(STEPS)}")

    names = [name for name in STEPS if name in selected]

    check_database()
    total_start = time.time()
    for name in names:
        print(f"\n=== {name} ===")
        start = time.time()
        STEPS[name]()
        print(f"--- {name} finished in {time.time() - start:.1f}s")

    print(f"\nAll done in {time.time() - total_start:.1f}s")

if __name__ == "__main__":
    main()