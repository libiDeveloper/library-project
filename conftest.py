"""מגדיר מסד SQLite זמני לבדיקות *לפני* טעינת האפליקציה (שמתחברת למסד ב-import)."""
import os
import sys
import uuid

_TEST_DB_PATH = os.path.join(os.path.dirname(__file__), f"_pytest_{uuid.uuid4().hex}.db")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TEST_DB_PATH}")

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pytest  # noqa: E402

from database.base import Base  # noqa: E402
from database.connection import engine  # noqa: E402
import models  # noqa: F401,E402


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if os.path.exists(_TEST_DB_PATH):
        os.remove(_TEST_DB_PATH)
