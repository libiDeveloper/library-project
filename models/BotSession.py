"""שיחות הבוט נשמרות במסד — כך הן שורדות הפעלה מחדש של השרת.

התשובות נשמרות כ-JSON (בסדר שבו הן ניתנו) כדי לשמור בדיוק על המבנה
שה-Controller משתמש בו. קישור "רכות" למשתמשת ולנופש (בלי ForeignKey):
שיחת רישום יכולה להתחיל לפני שיש רשומת משתמשת (טלפון חדש).
"""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, Text

from database.base import Base


class BotSession(Base):
    __tablename__ = "bot_sessions"

    SessionID = Column(Integer, primary_key=True, autoincrement=True)
    UserID = Column(Integer, nullable=True)
    VacationID = Column(Integer, nullable=True)
    GroupID = Column(Integer, nullable=True)
    Phone = Column(Text, nullable=False)
    Status = Column(Text, nullable=False, default="PENDING")
    CurrentQuestionID = Column(Text, nullable=True)
    AnswersJSON = Column(Text, nullable=False, default="[]")
    CreatedAt = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    UpdatedAt = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
