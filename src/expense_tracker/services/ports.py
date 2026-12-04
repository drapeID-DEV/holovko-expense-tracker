from collections.abc import Iterable, Iterator
from typing import Any, Protocol

from ..domain.models import Expense


class Source(Protocol):
    name: str

    def read(self) -> Iterator[dict[str, Any]]: ...


class ExpenseRepository(Protocol):
    """Interface for expense storage."""

    def add_many(self, expenses: Iterable[Expense]) -> int: ...

    def count(self) -> int: ...

    def by_city(self, city: str) -> list[Expense]: ...

    def top_cities(self, limit: int = 5) -> list[tuple[str, int]]: ...

    def average_amount(self) -> float | None: ...
