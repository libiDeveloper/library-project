"""השלמת מבנה המסד ליצירות קיימות.

`Base.metadata.create_all` יוצר רק טבלאות חסרות, ולכן עמודות חדשות
שנוספו למודל לא מתווספות למסד קיים. הקובץ הזה מוסיף אותן בעדינות
(ALTER TABLE ... ADD COLUMN) — בלי למחוק ובלי לשנות נתונים קיימים.
"""

from sqlalchemy import inspect, text

_ADDED_COLUMNS = [
    # (טבלה, עמודה, הגדרת SQL, ברירת מחדל לעדכון רשומות קיימות)
    ("vacations", "IsPublished", "BOOLEAN NOT NULL DEFAULT 0", None),
]


def ensure_columns(engine) -> None:
    inspector = inspect(engine)
    with engine.begin() as connection:
        for table, column, ddl, _default in _ADDED_COLUMNS:
            if not inspector.has_table(table):
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            if column in existing:
                continue
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
            print(f"[schema] נוספה עמודה {table}.{column}")


def ensure_schema(engine=None) -> None:
    if engine is None:
        from database.connection import engine as default_engine

        engine = default_engine
    ensure_columns(engine)
