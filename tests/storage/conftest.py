from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from expense_tracker.storage.db import make_engine, make_session_factory
from expense_tracker.storage.models import Base


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    """Create an isolated SQLite database for each test."""
    engine = make_engine(tmp_path / "test.db")

    try:
        Base.metadata.create_all(engine)
        factory = make_session_factory(engine)

        with factory() as db:
            yield db
    finally:
        engine.dispose()
