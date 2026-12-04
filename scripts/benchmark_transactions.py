import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROWS = 20_000


def benchmark(
    db_path: Path,
    commit_per_row: bool,
) -> float:
    connection = sqlite3.connect(db_path)

    try:
        connection.execute("""
            CREATE TABLE expenses (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                amount INTEGER,
                city TEXT NOT NULL,
                UNIQUE (title, category)
            )
        """)
        connection.commit()

        rows = [(f"expense_{i}", "other", 100, "Kyiv") for i in range(ROWS)]

        query = """
            INSERT INTO expenses (
                title, category, amount, city
            )
            VALUES (?, ?, ?, ?)
        """

        start = perf_counter()

        for row in rows:
            connection.execute(query, row)

            if commit_per_row:
                connection.commit()

        if not commit_per_row:
            connection.commit()

        elapsed = perf_counter() - start

        count = connection.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]

        assert count == ROWS

        return elapsed

    finally:
        connection.close()


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory)

        print(f"Rows: {ROWS}")

        print("\nRunning per-row commit benchmark...")
        per_row = benchmark(
            path / "per_row.db",
            commit_per_row=True,
        )

        print("Running single commit benchmark...")
        single = benchmark(
            path / "single.db",
            commit_per_row=False,
        )

        print("\n--- Results ---")
        print(f"Per-row commit: {per_row:.4f} s")
        print(f"Single commit: {single:.4f} s")
        print(f"Speedup: {per_row / single:.2f}x")

        print("\n--- Throughput ---")
        print(f"Per-row commit: {ROWS / per_row:.2f} rows/s")
        print(f"Single commit: {ROWS / single:.2f} rows/s")


if __name__ == "__main__":
    main()
