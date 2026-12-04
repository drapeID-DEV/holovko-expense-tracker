import argparse
import logging
from collections.abc import Callable
from pathlib import Path

from .config import settings
from .errors import ExpenseTrackerError, SourceError
from .logging_setup import setup
from .services.pipeline import Pipeline, PipelineStats
from .services.ports import Source
from .sources.csv_file import CsvSource
from .sources.jsonl import JsonlSource
from .storage.db import make_engine, make_session_factory, session_scope
from .storage.models import Base
from .storage.repository import SqlExpenseRepository

logger = logging.getLogger(__name__)

FACTORIES: dict[str, Callable[[Path], Source]] = {
    ".jsonl": JsonlSource,
    ".csv": CsvSource,
}


def run_with_storage(
    sources: list[Source],
    db_path: Path,
) -> PipelineStats:
    """Run the pipeline and save expenses to the database."""
    engine = make_engine(db_path)

    try:
        Base.metadata.create_all(engine)
        factory = make_session_factory(engine)

        with session_scope(factory) as session:
            repository = SqlExpenseRepository(
                session,
                batch_size=settings.batch_size,
            )
            return Pipeline(sources).run_into(repository)
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="expense-tracker")
    parser.add_argument("path", type=Path, help="Path to the input file")
    parser.add_argument(
        "--preview",
        type=int,
        help="Show the first N records",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show statistics",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Override the configured logging level",
    )
    parser.add_argument(
        "--db",
        type=Path,
        help="Path to the SQLite database",
    )

    args = parser.parse_args()
    if args.db is not None and args.preview is not None:
        parser.error("--db cannot be combined with --preview")
    setup(args.log_level or settings.log_level)
    factory = FACTORIES.get(args.path.suffix.lower())

    try:
        if factory is None:
            raise SourceError(f"unsupported file type: {args.path.suffix}")

        sources = [factory(args.path)]

        if args.db is not None:
            stats = run_with_storage(sources, args.db)
            expenses = []
        else:
            pipeline = Pipeline(sources)
            expenses = pipeline.run()
            stats = pipeline.stats

    except ExpenseTrackerError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc

    if args.preview is not None:
        for expense in expenses[: args.preview]:
            print(expense)
        print(f"Rows read: {stats.read}")
        return

    if args.stats or args.db is not None:
        print(f"Rows read: {stats.read}")
        print(f"Invalid rows: {stats.invalid}")
        print(f"Duplicates: {stats.duplicates}")
        print(f"Rows kept: {stats.kept}")

        if args.db is not None:
            print(f"Rows written: {stats.written}")

        if stats.amount_count:
            print(
                f"Amount: min={stats.amount_min} "
                f"max={stats.amount_max} "
                f"avg={stats.amount_avg:.2f}"
            )

        for city, count in stats.by_city.most_common():
            print(f" {city}: {count}")


if __name__ == "__main__":
    main()
