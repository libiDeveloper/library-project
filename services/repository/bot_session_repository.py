"""גישה לשיחות הבוט שבמסד.

ה-Controller עובד עם dict (כמו קודם), והמאגר ממיר אותו לטבלת bot_sessions
ובחזרה. התשובות נשמרות כ-JSON עם המרות לערכים שניתנים לשמירה
(למשל تاریخ → מחרוזת ISO), והקורא מחזיר אותן כמו שהן.
"""

import json
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from models import BotSession


def _to_jsonable(value):
    """המרה רקורסיבית של ערכים שאינם JSON (תאריכים, Decimal) לייצוג טקסטואלי."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _from_jsonable(value):
    """החזרת תאריכים ל-datetime רק בשדה CreatedAt (שאר הערכים נשמרים כפי שהם)."""
    if isinstance(value, dict):
        converted = {key: _from_jsonable(item) for key, item in value.items()}
        created_at = converted.get("CreatedAt")
        if isinstance(created_at, str):
            try:
                converted["CreatedAt"] = datetime.fromisoformat(created_at)
            except ValueError:
                converted.pop("CreatedAt", None)
        return converted
    if isinstance(value, list):
        return [_from_jsonable(item) for item in value]
    return value


class BotSessionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, session_id: int) -> dict | None:
        row = self.db.query(BotSession).filter(BotSession.SessionID == session_id).first()
        if not row:
            return None
        try:
            answers = json.loads(row.AnswersJSON or "[]")
        except (TypeError, ValueError):
            answers = []
        answers = _from_jsonable(answers)
        # רשומת "_meta" אינה תשובה — היא מה שידוע על הנופשת לפני שהרישום החל
        # (זהות שמורה + האם זוהתה כנופשת חוזרת).
        identity, welcome_back, completed = None, False, False
        if isinstance(answers, list):
            meta = next(
                (
                    item.get("ParsedValue")
                    for item in answers
                    if isinstance(item, dict) and item.get("QuestionID") == "_meta"
                ),
                None,
            )
            if isinstance(meta, dict):
                identity = meta.get("identity")
                welcome_back = bool(meta.get("welcome_back"))
                completed = bool(meta.get("completed"))
            answers = [
                item
                for item in answers
                if not (isinstance(item, dict) and item.get("QuestionID") == "_meta")
            ]
        return {
            "SessionID": row.SessionID,
            "UserID": row.UserID,
            "VacationID": row.VacationID,
            "GroupID": row.GroupID,
            "Phone": row.Phone,
            "Status": row.Status,
            "CurrentQuestionID": row.CurrentQuestionID,
            "CreatedAt": row.CreatedAt,
            "UpdatedAt": row.UpdatedAt,
            "answers": answers,
            "_identity": identity,
            "_welcome_back": welcome_back,
            "_completed": completed,
        }

    def create(
        self,
        *,
        phone: str,
        vacation_id: int | None = None,
        group_id: int | None = None,
    ) -> dict:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        row = BotSession(
            UserID=None,
            VacationID=vacation_id,
            GroupID=group_id,
            Phone=phone,
            Status="PENDING",
            CurrentQuestionID=None,
            AnswersJSON="[]",
            CreatedAt=now,
            UpdatedAt=now,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self.get(row.SessionID)

    def save(self, session: dict) -> None:
        """שמירת המצב הנוכחי של השיחה (עדכון של רשומה קיימת בלבד).

        מפתחות זמניים שמתחילים ב-"_" (כמו "_completed") נשארים בזיכרון השיחה
        ולא נשמרים — הם מתארים אירוע בתור אחד, לא מצב מתמשך.
        """
        answers = session.get("answers") or []
        row = (
            self.db.query(BotSession)
            .filter(BotSession.SessionID == session["SessionID"])
            .first()
        )
        if not row:
            return

        row.UserID = session.get("UserID")
        row.VacationID = session.get("VacationID")
        row.GroupID = session.get("GroupID")
        row.Phone = session.get("Phone") or ""
        row.Status = session.get("Status") or "PENDING"
        row.CurrentQuestionID = session.get("CurrentQuestionID")
        meta = {}
        if session.get("_identity"):
            meta["identity"] = session["_identity"]
        if session.get("_welcome_back"):
            meta["welcome_back"] = True
        if session.pop("_completed", None):
            # "התשובה הזו השלימה את הרישום" — נשמרת כדי שהשיחה תדע לכתוב את
            # הרישום במסד בתור הזה (אחרי טעינה מחדש הדגל בזיכרון נעלם).
            meta["completed"] = True
        if meta:
            answers = answers + [{"QuestionID": "_meta", "ParsedValue": meta}]
        row.AnswersJSON = json.dumps(_to_jsonable(answers), ensure_ascii=False)
        row.UpdatedAt = session.get("UpdatedAt") or datetime.now(timezone.utc).replace(tzinfo=None)
        self.db.commit()
