import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL") or (
    "mssql+pyodbc://@"
    "(localdb)\\MSSQLLocalDB/"
    "smart_stay"
    "?driver=ODBC+Driver+17+for+SQL+Server"
    "&trusted_connection=yes"
)

connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}

# pyodbc נדרש רק כשמתחברים ל-SQL Server (mssql+pyodbc). ב-CI ובסביבות
# שרצות על SQLite אין צורך להתקין אותו — לכן הוא אופציונלי ב-requirements.txt
# ומופיע רק אם הכתובת מבקשת אותו.
try:
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
except ModuleNotFoundError as exc:  # pragma: no cover - תלוי בסביבה
    if "pyodbc" in str(exc):
        raise RuntimeError(
            "התחברות ל-SQL Server דורשת את החבילה pyodbc. "
            "התקינו אותה (pip install pyodbc) או הגדירו DATABASE_URL ל-SQLite."
        ) from exc
    raise

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)
