from collections.abc import Iterable
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from ..domain.models import Expense
from .models import ExpenseRow


def _to_row(expense: Expense) -> dict[str, object]:
    """Convert a domain expense into database values."""
    return {
        "title": expense.title,
        "category": expense.category,
        "amount": expense.amount,
        "city": expense.city,
    }


def _to_domain(row: ExpenseRow) -> Expense:
    """Convert a database row into a domain expense."""
    return Expense(
        title=row.title,
        category=row.category,
        amount=row.amount,
        city=row.city,
    )


class SqlExpenseRepository:
    """SQLAlchemy implementation of expense storage."""

    def __init__(
        self,
        session: Session,
        batch_size: int = 1000,
    ) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size must be positive")

        self._session = session
        self._batch_size = batch_size

    def add_many(self, expenses: Iterable[Expense]) -> int:
        """Insert expenses in batches without creating duplicates."""
        written = 0
        batch: list[dict[str, object]] = []

        for expense in expenses:
            batch.append(_to_row(expense))

            if len(batch) >= self._batch_size:
                written += self._flush(batch)
                batch = []

        if batch:
            written += self._flush(batch)

        return written

    def _flush(self, batch: list[dict[str, object]]) -> int:
        """Insert a batch and ignore duplicate expenses."""
        statement = sqlite_insert(ExpenseRow).values(batch)

        statement = statement.on_conflict_do_nothing(
            index_elements=["title", "category"],
        )

        result = cast(
            CursorResult[tuple[object, ...]],
            self._session.execute(statement),
        )

        return result.rowcount

    def count(self) -> int:
        """Return the total number of stored expenses."""
        statement = select(func.count()).select_from(ExpenseRow)

        return int(self._session.execute(statement).scalar_one())

    def by_city(self, city: str) -> list[Expense]:
        """Return expenses from a city ordered by title."""
        statement = (
            select(ExpenseRow)
            .where(ExpenseRow.city == city)
            .order_by(ExpenseRow.title, ExpenseRow.id)
        )

        rows = self._session.scalars(statement).all()

        return [_to_domain(row) for row in rows]

    def top_cities(self, limit: int = 5) -> list[tuple[str, int]]:
        """Return cities ranked by expense count."""
        statement = (
            select(ExpenseRow.city, func.count().label("n"))
            .group_by(ExpenseRow.city)
            .order_by(func.count().desc(), ExpenseRow.city)
            .limit(limit)
        )

        rows = self._session.execute(statement).all()

        return [(city, int(n)) for city, n in rows]

    def average_amount(self) -> float | None:
        """Return the average of known expense amounts."""
        statement = select(func.avg(ExpenseRow.amount))

        result: float | None = self._session.execute(statement).scalar_one()

        return float(result) if result is not None else None
