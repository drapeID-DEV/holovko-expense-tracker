from sqlalchemy.orm import Session

from expense_tracker.domain.models import Expense
from expense_tracker.storage.repository import SqlExpenseRepository


def test_empty_repository(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    assert repository.count() == 0
    assert repository.by_city("Kyiv") == []
    assert repository.top_cities() == []
    assert repository.average_amount() is None


def test_add_many(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    expenses = [
        Expense("food", "groceries", 100, "Kyiv"),
        Expense("bus", "transport", 50, "Lviv"),
    ]

    assert repository.add_many(expenses) == 2
    assert repository.count() == 2


def test_add_many_is_idempotent(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    expenses = [
        Expense("food", "groceries", 100, "Kyiv"),
        Expense("bus", "transport", 50, "Lviv"),
    ]

    assert repository.add_many(expenses) == 2
    assert repository.add_many(expenses) == 0
    assert repository.count() == 2


def test_duplicate_in_same_batch(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    expense = Expense("food", "groceries", 100, "Kyiv")

    assert repository.add_many([expense, expense]) == 1
    assert repository.count() == 1


def test_same_title_different_category(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    expenses = [
        Expense("payment", "food", 100, "Kyiv"),
        Expense("payment", "transport", 50, "Kyiv"),
    ]

    assert repository.add_many(expenses) == 2
    assert repository.count() == 2


def test_by_city(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    repository.add_many(
        [
            Expense("water", "groceries", 30, "Kyiv"),
            Expense("bus", "transport", 50, "Lviv"),
            Expense("apple", "groceries", 20, "Kyiv"),
        ]
    )

    result = repository.by_city("Kyiv")

    assert len(result) == 2
    assert [expense.title for expense in result] == [
        "apple",
        "water",
    ]
    assert all(expense.city == "Kyiv" for expense in result)


def test_average_amount(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    repository.add_many(
        [
            Expense("food", "groceries", 100, "Kyiv"),
            Expense("bus", "transport", 200, "Lviv"),
            Expense("gift", "other", None, "Kyiv"),
        ]
    )

    assert repository.average_amount() == 150.0


def test_top_cities(session: Session) -> None:
    repository = SqlExpenseRepository(session)

    repository.add_many(
        [
            Expense("food", "groceries", 100, "Kyiv"),
            Expense("water", "groceries", 30, "Kyiv"),
            Expense("bus", "transport", 50, "Lviv"),
            Expense("gift", "other", 200, "Odesa"),
        ]
    )

    assert repository.top_cities(limit=2) == [
        ("Kyiv", 2),
        ("Lviv", 1),
    ]


def test_add_many_multiple_batches(session: Session) -> None:
    repository = SqlExpenseRepository(session, batch_size=2)

    expenses = [Expense(f"expense_{i}", "other", 100, "Kyiv") for i in range(5)]

    assert repository.add_many(expenses) == 5
    assert repository.count() == 5
