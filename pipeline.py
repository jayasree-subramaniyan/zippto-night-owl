"""Build the cleaned Zippto SQLite database from raw dataset CSVs."""

import csv
import pathlib
import sqlite3

HERE = pathlib.Path(__file__).resolve().parent

# Mapping of (sqlite_table_name, csv_file_stem)
INPUT_TABLES = [
    ("raw_orders", "orders"),
    ("stores", "stores"),
    ("experiment", "experiment_assignment"),
    ("cost_rider", "cost_rider_by_hour"),
]


def build_db(data_dir, db_path=":memory:"):
    """Load raw CSVs from data_dir into SQLite and execute sql/01_clean.sql."""
    data = pathlib.Path(data_dir)
    db = sqlite3.connect(db_path)

    for table, filename in INPUT_TABLES:
        with open(data / f"{filename}.csv", newline="", encoding="utf-8") as f:
            rows = csv.reader(f)
            cols = next(rows)
            db.execute(f"CREATE TABLE {table} ({','.join(cols)})")
            db.executemany(
                f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows
            )

    clean_sql = (HERE / "sql" / "01_clean.sql").read_text(encoding="utf-8")
    db.executescript(clean_sql)
    return db
