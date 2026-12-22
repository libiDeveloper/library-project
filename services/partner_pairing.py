"""שותפות לחדר — התאמה הדדית, שמירת בקשה ממתינה, ותזכורת חוזרת.

הכלל: שותפות נשמרת ל*שיבוץ* (PartnerRequest) רק כששתי הצדדות ביקשו זו את
זו לאותו נופש. כל בקשה אחרת נשמרת כ-PartnerRequestStatus ‏"pending" —
כדי שנדע לספר למשתמשת שהחברה שלה טרם ביקשה אותה (או טרם נרשמה), ולהזכיר
לה בכל שיחה חוזרת.

המודול לא יודע על שיחות — הוא מטפל רק במצב השותפות במסד, ומחזיר למתקשר
תוצאה מובנית שהוא מתרגם להודעות.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import PartnerRequest, PartnerRequestStatus, User, VacationersCustomers
from services.repository.user_repository import UserRepository, normalize_phone

# תזכורת חוזרת — לא בכל הודעה, אלא פעם ביום.
REMINDER_INTERVAL = timedelta(hours=24)


def _digit_phone(phone: str | None) -> str:
    return normalize_phone(phone) or ""


def _find_user_by_phone(db: Session, phone: str | None) -> User | None:
    wanted = _digit_phone(phone)
    if not wanted:
        return None
    for candidate in UserRepository(db).get_all():
        if _digit_phone(candidate.Phone) == wanted:
            return candidate
    return None


def _registered_for_vacation(db: Session, user_id: int, vacation_id: int) -> bool:
    return (
        db.query(VacationersCustomers)
        .filter(
            VacationersCustomers.UserID == user_id,
            VacationersCustomers.VacationID == vacation_id,
        )
        .first()
        is not None
    )


def _find_request_status(db: Session, user_id: int, vacation_id: int, partner_phone: str) -> PartnerRequestStatus | None:
    return (
        db.query(PartnerRequestStatus)
        .filter(
            PartnerRequestStatus.UserID == user_id,
            PartnerRequestStatus.VacationID == vacation_id,
            PartnerRequestStatus.PartnerPhone == _digit_phone(partner_phone),
            PartnerRequestStatus.Status == "pending",
        )
        .first()
    )


def _save_status(
    db: Session,
    *,
    user_id: int,
    vacation_id: int,
    partner_phone: str,
    partner_user_id: int | None = None,
    reciprocal_request_id: int | None = None,
) -> PartnerRequestStatus:
    normalized = _digit_phone(partner_phone)
    status = _find_request_status(db, user_id, vacation_id, normalized)
    if not status:
        status = PartnerRequestStatus(
            UserID=user_id,
            VacationID=vacation_id,
            PartnerPhone=normalized,
            Status="pending",
        )
        db.add(status)
    status.PartnerUserID = partner_user_id
    status.ReciprocalRequestID = reciprocal_request_id
    status.UpdatedAt = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(status)
    return status


def _close_status(db: Session, *, user_id: int, vacation_id: int, partner_user_id: int | None, partner_phone: str | None) -> None:
    """סוגר בקשת "ממתינה" של המשתמשת כלפי השותפה — אחרי שההתאמה נעשתה."""
    query = db.query(PartnerRequestStatus).filter(
        PartnerRequestStatus.UserID == user_id,
        PartnerRequestStatus.VacationID == vacation_id,
        PartnerRequestStatus.Status == "pending",
    )
    status = None
    if partner_user_id is not None:
        status = query.filter(
            or_(
                PartnerRequestStatus.PartnerUserID == partner_user_id,
                PartnerRequestStatus.PartnerPhone == _digit_phone(partner_phone),
            )
        ).first()
    if status is None and partner_phone:
        status = query.filter(PartnerRequestStatus.PartnerPhone == _digit_phone(partner_phone)).first()
    if status:
        status.Status = "matched"
        status.UpdatedAt = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()


def _has_partner_request(db: Session, user_a: int, user_b: int, vacation_id: int) -> PartnerRequest | None:
    return (
        db.query(PartnerRequest)
        .filter(
            PartnerRequest.VacationID == vacation_id,
            or_(
                (PartnerRequest.UserIDMember1 == user_a) & (PartnerRequest.UserIDMember2 == user_b),
                (PartnerRequest.UserIDMember1 == user_b) & (PartnerRequest.UserIDMember2 == user_a),
            ),
        )
        .first()
    )


def _would_create_chain(db: Session, user_a: int, user_b: int, vacation_id: int) -> str | None:
    """מונע שרשרת שותפויות (א→ב→ג), שהיא סתירה מובנית: א וב חייבות להיות יחד וגם ב וג.

    מחזיר את שמה של השלישית, או None אם הבקשה בטוחה.
    """
    requests = (
        db.query(PartnerRequest)
        .filter(PartnerRequest.VacationID == vacation_id)
        .all()
    )
    for request in requests:
        if user_b not in (request.UserIDMember1, request.UserIDMember2):
            continue
        third = request.UserIDMember2 if request.UserIDMember1 == user_b else request.UserIDMember1
        if third in (None, user_a, user_b):
            continue
        other = db.query(User).filter(User.UserID == third).first()
        return other.Name if other and other.Name else f"משתמשת #{third}"
    return None


def record_request(
    db: Session,
    *,
    user_id: int,
    vacation_id: int,
    partner_phone: str,
    partner_name_hint: str | None = None,
) -> dict:
    """רושמת בקשת שותפות של משתמשת רשומה.

    מחזיר dict:
      kind: "matched" | "partner_not_registered" | "partner_not_requested" | "chain" | "self"
      partner_name: השם אם הוא ידוע
      partner_phone: הטלפון המנורמל
      request_id: מזהה PartnerRequest כשנוצרה התאמה הדדית
    """
    normalized = _digit_phone(partner_phone)
    if not normalized or len(normalized) < 9:
        return {"kind": "invalid", "partner_name": None, "partner_phone": None}

    me = db.query(User).filter(User.UserID == user_id).first()
    if not me:
        return {"kind": "invalid", "partner_name": None, "partner_phone": normalized}
    if _digit_phone(me.Phone) == normalized:
        return {"kind": "self", "partner_name": me.Name, "partner_phone": normalized}

    partner = _find_user_by_phone(db, normalized)
    if partner is None or not _registered_for_vacation(db, partner.UserID, vacation_id):
        _save_status(db, user_id=user_id, vacation_id=vacation_id, partner_phone=normalized)
        return {
            "kind": "partner_not_registered",
            "partner_name": (partner.Name if partner else partner_name_hint),
            "partner_phone": normalized,
        }

    # האם השותפה כבר ביקשה אותי? (בקשה שלה כלפי — PartnerRequest, או בקשה ממתינה שלה)
    her_request = (
        db.query(PartnerRequest)
        .filter(
            PartnerRequest.VacationID == vacation_id,
            (PartnerRequest.UserIDMember1 == partner.UserID) & (PartnerRequest.UserIDMember2 == user_id),
        )
        .first()
    )
    her_pending = (
        db.query(PartnerRequestStatus)
        .filter(
            PartnerRequestStatus.UserID == partner.UserID,
            PartnerRequestStatus.VacationID == vacation_id,
            PartnerRequestStatus.Status == "pending",
            or_(
                PartnerRequestStatus.PartnerUserID == user_id,
                PartnerRequestStatus.PartnerPhone == _digit_phone(me.Phone),
            ),
        )
        .first()
    )

    if her_request or her_pending:
        existing = _has_partner_request(db, me.UserID, partner.UserID, vacation_id)
        if existing:
            _save_status(
                db,
                user_id=user_id,
                vacation_id=vacation_id,
                partner_phone=normalized,
                partner_user_id=partner.UserID,
                reciprocal_request_id=existing.PartnerRequestID,
            )
            _close_status(db, user_id=user_id, vacation_id=vacation_id, partner_user_id=partner.UserID, partner_phone=normalized)
            _close_status(db, user_id=partner.UserID, vacation_id=vacation_id, partner_user_id=user_id, partner_phone=me.Phone)
            return {
                "kind": "matched",
                "partner_name": partner.Name,
                "partner_phone": normalized,
                "request_id": existing.PartnerRequestID,
            }
        chain = _would_create_chain(db, me.UserID, partner.UserID, vacation_id)
        if chain:
            return {"kind": "chain", "partner_name": partner.Name, "partner_phone": normalized, "blocked_by": chain}
        request = PartnerRequest(
            UserIDMember1=me.UserID,
            UserIDMember2=partner.UserID,
            VacationID=vacation_id,
        )
        db.add(request)
        db.commit()
        db.refresh(request)
        _save_status(
            db,
            user_id=user_id,
            vacation_id=vacation_id,
            partner_phone=normalized,
            partner_user_id=partner.UserID,
            reciprocal_request_id=request.PartnerRequestID,
        )
        _close_status(db, user_id=user_id, vacation_id=vacation_id, partner_user_id=partner.UserID, partner_phone=normalized)
        _close_status(db, user_id=partner.UserID, vacation_id=vacation_id, partner_user_id=user_id, partner_phone=me.Phone)
        return {
            "kind": "matched",
            "partner_name": partner.Name,
            "partner_phone": normalized,
            "request_id": request.PartnerRequestID,
        }

    # השותפה רשומה אבל לא ביקשה אותי — שומרים בקשה ממתינה, ומציעים לשלוח לה.
    status = _save_status(
        db,
        user_id=user_id,
        vacation_id=vacation_id,
        partner_phone=normalized,
        partner_user_id=partner.UserID,
    )
    return {
        "kind": "partner_not_requested",
        "partner_name": partner.Name,
        "partner_phone": normalized,
        "status_id": status.StatusID,
    }


def _status_message(status: PartnerRequestStatus, partner: User | None) -> str:
    name = (partner.Name if partner else "") or "החברה שביקשת"
    if partner is None:
        return (
            f"הבקשה לשותפות עם {status.PartnerPhone} שמורה אצלנו. "
            "ממתינה לרישום שלה לנופש — ברגע שתירשם נבדוק אם גם היא ביקשה אותך."
        )
    return (
        f"הבקשה לשותפות עם {name} שמורה אצלנו. "
        f"{name} עדיין לא ביקשה אותך בחזרה — נוכל לשלוח לה תזכורת, "
        "והשיבוץ ייעשה רק אם גם היא תבקש אותך."
    )


def pending_messages(db: Session, *, user_id: int, vacation_id: int, remind: bool = True) -> list[str]:
    """הבקשות שעדיין ממתינות — האם להציג לנופשת הזכרה עכשיו?

    remind=True מפעיל את התזכורת החוזרת (פעם ב-24 שעות). ההצגה מלאה
    (בלי לנהל ספירה) כשקוראים עם remind=False — למשל בעמוד "השיבוץ שלי".
    """
    statuses = (
        db.query(PartnerRequestStatus)
        .filter(
            PartnerRequestStatus.UserID == user_id,
            PartnerRequestStatus.VacationID == vacation_id,
            PartnerRequestStatus.Status == "pending",
        )
        .all()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    messages = []
    for status in statuses:
        if remind and status.LastReminderAt and now - status.LastReminderAt < REMINDER_INTERVAL:
            continue
        partner = None
        if status.PartnerUserID:
            partner = db.query(User).filter(User.UserID == status.PartnerUserID).first()
        messages.append(_status_message(status, partner))
        if remind:
            status.LastReminderAt = now
            db.commit()
    return messages


def pending_for_user(db: Session, *, user_id: int, vacation_id: int) -> list[dict]:
    """פירוט הבקשות הממתינות — לתצוגה ב"השיבוץ שלי".

    Sendable=True כשהחברה רשומה ולא ביקשה בחזרה — ואז אפשר להציע "שליחת בקשה".
    """
    statuses = (
        db.query(PartnerRequestStatus)
        .filter(
            PartnerRequestStatus.UserID == user_id,
            PartnerRequestStatus.VacationID == vacation_id,
            PartnerRequestStatus.Status == "pending",
        )
        .all()
    )
    result = []
    for status in statuses:
        partner = None
        if status.PartnerUserID:
            partner = db.query(User).filter(User.UserID == status.PartnerUserID).first()
        result.append(
            {
                "PartnerPhone": status.PartnerPhone,
                "PartnerName": partner.Name if partner else None,
                "PartnerRegistered": partner is not None,
                "Sendable": partner is not None,
            }
        )
    return result


def send_reminder(db: Session, *, user_id: int, vacation_id: int, partner_phone: str) -> dict:
    """'שליחת בקשה' לשותפה רשומה שלא ביקשה בחזרה — נשמרת כאישור קריאה שלנו.

    אין במערכת ערוץ הודעות יוצא, ולכן הפעולה מסמנת שהמשתמשת אישרה שנשלח
    לחברה תזכורת לפנות אליה ולבקש אותה בהרשמה שלה.
    """
    normalized = _digit_phone(partner_phone)
    status = _find_request_status(db, user_id, vacation_id, normalized)
    if not status:
        return {"sent": False, "message": "לא נמצאה בקשת שותפות ממתינה עם המספר הזה."}
    status.LastReminderAt = datetime.now(timezone.utc).replace(tzinfo=None)
    status.UpdatedAt = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    partner = db.query(User).filter(User.UserID == status.PartnerUserID).first() if status.PartnerUserID else None
    name = (partner.Name if partner else "") or normalized
    return {
        "sent": True,
        "message": f"רשמתי שנשלחה תזכורת ל{name}. הבקשה תושלם כשהיא תבקש אותך בהרשמה שלה.",
    }
