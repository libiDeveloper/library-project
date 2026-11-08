from database.connection import engine
from database.base import Base
from database.ensure_schema import ensure_columns

import models  # noqa: F401

print("Creating tables...")
Base.metadata.create_all(bind=engine)
ensure_columns(engine)
print("DONE - tables created")