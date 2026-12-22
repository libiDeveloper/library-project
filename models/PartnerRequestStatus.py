from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
)

from database.base import Base


class PartnerRequestStatus(Base):
    """בקשת שותפות לחדר שממתינה — למשל כשהחברה המבוקשת טרם נרשמה.

    הרשומה נשמרת מרגע שהנרשמת ביקשה להיות יחד עם חברה, ומשמשת לתזכורת
    חוזרת עד שהבקשה תיענה (בקשה הדדית) או תבוטל.
    """

    __tablename__ = "partner_request_statuses"

    StatusID = Column(
        Integer,
        primary_key=True
    )

    # מי ביקשה את השותפות
    UserID = Column(
        Integer,
        ForeignKey("users.UserID"),
        nullable=False,
        index=True
    )

    VacationID = Column(
        Integer,
        ForeignKey("vacations.VacationID"),
        nullable=False,
        index=True
    )

    # מספר הטלפון כפי שהוזן — גם אם החברה טרם נרשמה
    PartnerPhone = Column(
        String,
        nullable=False
    )

    # מזהה המשתמשת אם היא כבר רשומה במערכת
    PartnerUserID = Column(
        Integer,
        ForeignKey("users.UserID"),
        nullable=True
    )

    # pending | matched | declined | cancelled
    Status = Column(
        String,
        default="pending",
        nullable=False,
        index=True
    )

    # הבקשה ההדדית שהחברה שלחה (אם הייתה) — לקישור בין השניים
    ReciprocalRequestID = Column(
        Integer,
        ForeignKey("partner_requests.PartnerRequestID"),
        nullable=True
    )

    LastReminderAt = Column(
        DateTime,
        nullable=True
    )

    CreatedAt = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False
    )

    UpdatedAt = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False
    )
