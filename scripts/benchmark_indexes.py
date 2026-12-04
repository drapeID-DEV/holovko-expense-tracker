import sqlite3
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

DB_PATH = Path("data/expenses.db")
REPEATS = 100


def measure(
    connection: sqlite3.Connection,
    query: str,
    value: str,
) -> float:
    connection.execute(query, (value,)).fetchall()

    times = []

    for _ in range(REPEATS):
        start = perf_counter()
        connection.execute(query, (value,)).fetchall()
        times.append(perf_counter() - start)

    return median(times) * 1000


def benchmark_column(
    source: sqlite3.Connection,
    column: str,
    db_path: Path,
) -> None:
    connection = sqlite3.connect(db_path)

    try:
        source.backup(connection)

        connection.execute("CREATE TABLE benchmark AS SELECT * FROM expenses")
        connection.commit()

        total, distinct = connection.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT {column}) FROM benchmark"
        ).fetchone()

        value = connection.execute(
            f"SELECT {column} FROM benchmark "
            f"GROUP BY {column} "
            "ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()[0]

        query = f"SELECT * FROM benchmark WHERE {column} = ?"

        size_before = db_path.stat().st_size

        plan_before = connection.execute(
            f"EXPLAIN QUERY PLAN {query}",
            (value,),
        ).fetchall()

        time_before = measure(connection, query, value)

        connection.execute(f"CREATE INDEX ix_benchmark_{column} " f"ON benchmark ({column})")
        connection.commit()

        size_after = db_path.stat().st_size

        plan_after = connection.execute(
            f"EXPLAIN QUERY PLAN {query}",
            (value,),
        ).fetchall()

        time_after = measure(connection, query, value)

        print(f"\n--- Column: {column} ---")
        print(f"Total rows: {total}")
        print(f"Distinct values: {distinct}")
        print(f"Selectivity: {distinct / total:.4%}")
        print(f"Search value: {value}")
        print(f"Without index: {time_before:.4f} ms")
        print(f"With index: {time_after:.4f} ms")
        print(f"Speedup: {time_before / time_after:.2f}x")
        print(f"Plan without index: {plan_before}")
        print(f"Plan with index: {plan_after}")
        print(f"Size without index: {size_before / 1024:.2f} KiB")
        print(f"Size with index: {size_after / 1024:.2f} KiB")
        print(f"Index overhead: {(size_after - size_before) / 1024:.2f} KiB")

    finally:
        connection.close()


def main() -> None:
    if not DB_PATH.is_file():
        raise FileNotFoundError(DB_PATH)

    source = sqlite3.connect(DB_PATH)

    try:
        count = source.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]

        if count == 0:
            raise RuntimeError("The expenses table is empty")

        with TemporaryDirectory() as directory:
            for column in ("title", "city"):
                benchmark_column(
                    source,
                    column,
                    Path(directory) / f"{column}.db",
                )
    finally:
        source.close()


if __name__ == "__main__":
    main()
