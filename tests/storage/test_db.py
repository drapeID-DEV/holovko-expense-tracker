from pathlib import Path

import pytest

from expense_tracker.domain.models import Expense
from expense_tracker.errors import StorageError
from expense_tracker.storage.db import (
    make_engine,
    make_session_factory,
    session_scope,
)
from expense_tracker.storage.models import Base
from expense_tracker.storage.repository import SqlExpenseRepository


def test_failed_transaction_rolls_everything_back(
    tmp_path: Path,
) -> None:
    engine = make_engine(tmp_path / "rollback.db")

    try:
        Base.metadata.create_all(engine)
        factory = make_session_factory(engine)

        with (
            pytest.raises(StorageError, match="transaction failed"),
            session_scope(factory) as session,
        ):
            repository = SqlExpenseRepository(session)

            expenses = [
                Expense("food", "groceries", 100, "Kyiv"),
                Expense("bus", "transport", 50, "Lviv"),
            ]

            assert repository.add_many(expenses) == 2
            assert repository.count() == 2

            raise RuntimeError("Simulated transaction failure")

        with session_scope(factory) as session:
            repository = SqlExpenseRepository(session)

            assert repository.count() == 0

    finally:
        engine.dispose()
