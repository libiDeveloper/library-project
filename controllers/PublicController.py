"""נקודות קצה ציבוריות (ללא הרשאות) עבור דף הנופשת ב-Frontend.

חושפות רק מידע שהנופשת אמורה לראות: פרטי הנופש והמלון שלה, ההעדפות הזמינות,
והשיבוץ שלה עצמה. אין כאן נתונים של נופשות אחרות.
"""

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from bot.flow import QUESTIONS, get_question
from bot.llm import llm_service
from database.dependencies import get_db
from models import (
    Hotel,
    Placement,
    Preferences,
    Room,
    User,
    Vacation,
    VacationersCustomers,
)
from services import partner_pairing, registration_chat
from services.repository.user_repository import UserRepository
from services.site_assistant import site_assistant_reply

router = APIRouter(prefix="/public", tags=["Public"])


class ChatStartDTO(BaseModel):
    VacationID: int


class AssistantQuestionDTO(BaseModel):
    question: str = Field(..., max_length=1000)
    history: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/ai-status")
def public_ai_status():
    """מצב העוזר החכם — שקוף ללקוח: live=false פירושו תשובות מהמידע בלבד."""
    return llm_service.status()


@router.get("/assistant")
def public_assistant_questions():
    """שאלות לדוגמה לעוזר האתר — לתוויות ההצעה בצ'אט."""
    return [
        "מתי הנופש הבא?",
        "איפה מתקיים הנופש?",
        "מה מחיר הבסיס לאדם?",
        "אילו העדפות חדר אפשר לבקש?",
        "איך נרשמים?",
    ]


@router.post("/assistant")
def public_assistant(payload: AssistantQuestionDTO, db: Session = Depends(get_db)):
    """עוזר האתר (Claude) — עונה רק מתוך נתוני הנופשים וההעדפות שבמסד."""
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="צריך לכתוב שאלה")
    return site_assistant_reply(db, question, payload.history)


@router.post("/chat/start")
def public_chat_start(payload: ChatStartDTO, db: Session = Depends(get_db)):
    """פתיחת שיחת הרשמה. כל ההודעות הבאות נשלחות ל-/public/chat."""
    return registration_chat.start_session(db, vacation_id=payload.VacationID)


class ChatTurnDTO(BaseModel):
    SessionID: int | None = None
    VacationID: int | None = None
    message: str = Field(..., max_length=2000)


@router.post("/chat")
def public_chat(payload: ChatTurnDTO, db: Session = Depends(get_db)):
    """הודעה חופשית בשיחת ההרשמה — תשובה, שאלה, או כמה פרטים בהודעה אחת."""
    return registration_chat.send_message(
        db,
        session_id=payload.SessionID,
        vacation_id=payload.VacationID,
        message=payload.message,
    )

QUESTIONS_BY_ID = {question["id"]: question for question in QUESTIONS}


def _get_vacation_or_404(db: Session, vacation_id: int) -> Vacation:
    vacation = db.query(Vacation).filter(Vacation.VacationID == vacation_id).first()
    if not vacation:
        raise HTTPException(status_code=404, detail="הנופש לא נמצא")
    return vacation


def _phone_key(phone: str | None) -> str:
    """מפתח השוואה לטלפון: ספרות בלבד, וקידומת ‎+972‎ מומרת ל‑0 — "0501…" ו‑"‎+972-50-1…" אותו מספר."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("972"):
        digits = "0" + digits[3:]
    return digits


@router.get("/vacations/{vacation_id}")
def public_vacation(vacation_id: int, db: Session = Depends(get_db)):
    vacation = _get_vacation_or_404(db, vacation_id)
    hotel = db.query(Hotel).filter(Hotel.HotelID == vacation.HotelID).first()

    return {
        "VacationID": vacation.VacationID,
        "StartV": vacation.StartV.isoformat() if vacation.StartV else None,
        "EndV": vacation.EndV.isoformat() if vacation.EndV else None,
        "Program": vacation.Program,
        "BasicCost": float(vacation.BasicCost) if vacation.BasicCost is not None else None,
        "hotel": {
            "HotelID": hotel.HotelID,
            "Name": hotel.Name,
            "Address": hotel.Address,
            "Kosher": hotel.Kosher,
        }
        if hotel
        else None,
    }


@router.get("/vacations")
def public_vacations(db: Session = Depends(get_db)):
    """נופשים שפורסמו באתר וטרם הסתיימו — לשימוש במסך בחירת נופש.

    נופש שהסתיים אינו מוצג (אין לאן להירשם), ופרסום נופש עבר עדיין אפשרי
    כדי שההרשמות והשיבוצים שהתקבלו לא ייעלמו — ולכן כאן מוחרג מהרשימה בלבד.
    """
    today = date.today()
    vacations = (
        db.query(Vacation)
        .filter(Vacation.IsPublished.is_(True), Vacation.EndV >= today)
        .order_by(Vacation.StartV.desc(), Vacation.VacationID.desc())
        .all()
    )
    hotels = {hotel.HotelID: hotel for hotel in db.query(Hotel).all()}

    return [
        {
            "VacationID": vacation.VacationID,
            "StartV": vacation.StartV.isoformat() if vacation.StartV else None,
            "EndV": vacation.EndV.isoformat() if vacation.EndV else None,
            "BasicCost": float(vacation.BasicCost) if vacation.BasicCost is not None else None,
            "hotel_name": hotels[vacation.HotelID].Name if vacation.HotelID in hotels else None,
        }
        for vacation in vacations
    ]


@router.get("/hotels")
def public_hotels(db: Session = Depends(get_db)):
    """שמות המלונות בלבד — לתצוגה בכרטיסי הנופש."""
    return [
        {"HotelID": hotel.HotelID, "Name": hotel.Name, "Address": hotel.Address, "Kosher": hotel.Kosher}
        for hotel in db.query(Hotel).order_by(Hotel.Name).all()
    ]


@router.get("/vacations/{vacation_id}/hotel")
def public_vacation_hotel(vacation_id: int, db: Session = Depends(get_db)):
    """פרטי המלון של הנופש וכל החדרים בו — לצפייה לפני בחירת העדפות."""
    vacation = _get_vacation_or_404(db, vacation_id)
    hotel = db.query(Hotel).filter(Hotel.HotelID == vacation.HotelID).first()
    if not hotel:
        raise HTTPException(status_code=404, detail="המלון לא נמצא")

    rooms = (
        db.query(Room)
        .filter(Room.HotelID == hotel.HotelID)
        .order_by(Room.Floor, Room.RoomNumber)
        .all()
    )
    return {
        "hotel": {
            "HotelID": hotel.HotelID,
            "Name": hotel.Name,
            "Address": hotel.Address,
            "Kosher": hotel.Kosher,
        },
        "rooms": [
            {
                "RoomID": room.RoomID,
                "RoomNumber": room.RoomNumber,
                "Floor": room.Floor,
                "NumberOfBeds": room.NumberOfBeds,
            }
            for room in rooms
        ],
    }


@router.get("/vacations/{vacation_id}/preferences")
def public_preferences(vacation_id: int, db: Session = Depends(get_db)):
    _get_vacation_or_404(db, vacation_id)
    preferences = db.query(Preferences).order_by(Preferences.PreferencesID).all()
    return [
        {"PreferencesID": preference.PreferencesID, "PreferenceType": str(preference.PreferenceType)}
        for preference in preferences
    ]


@router.get("/questions")
def public_questions():
    """שאלות תהליך ההרשמה — כדי שה-Frontend לא ישכפל טקסטים מהשרת."""
    return [
        {
            "id": question["id"],
            "text": question["text"],
            "type": question["type"],
            "required": question.get("required", False),
            "only_for": question.get("only_for"),
        }
        for question in QUESTIONS
    ]


@router.get("/questions/{question_id}")
def public_question(question_id: str):
    question = QUESTIONS_BY_ID.get(question_id) or get_question(question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@router.get("/vacations/{vacation_id}/my-placement")
def public_my_placement(
    vacation_id: int,
    phone: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    """השיבוץ של הנופשת עצמה — לפי מספר הטלפון שהיא הזינה בהרשמה."""
    _get_vacation_or_404(db, vacation_id)

    digits = _phone_key(phone)
    if not digits:
        raise HTTPException(status_code=400, detail="צריך להזין מספר טלפון")
    if len(digits) < 9:
        raise HTTPException(status_code=400, detail="מספר טלפון לא תקין")

    user = next(
        (
            candidate
            for candidate in UserRepository(db).get_all()
            if _phone_key(candidate.Phone) == digits
        ),
        None,
    )
    if not user:
        raise HTTPException(status_code=404, detail="לא נמצאה הרשמה עם מספר טלפון זה")

    vacation_customer = (
        db.query(VacationersCustomers)
        .filter(
            VacationersCustomers.UserID == user.UserID,
            VacationersCustomers.VacationID == vacation_id,
        )
        .first()
    )
    if not vacation_customer:
        raise HTTPException(status_code=404, detail="לא נמצאה הרשמה לנופש זה")

    # בקשות שותפות שעדיין ממתינות — מוצגות גם כאן, בלי לצרוך את התזכורת של הצ'אט.
    partner_pending = partner_pairing.pending_for_user(
        db, user_id=user.UserID, vacation_id=vacation_id
    )

    placement = (
        db.query(Placement)
        .filter(Placement.VacationersCustomersID == vacation_customer.VacationIDForCustomers)
        .first()
    )
    if not placement:
        return {
            "room": None,
            "message": "השיבוץ לחדרים טרם פורסם. נעדכן בקרוב.",
            "partner_pending": partner_pending,
        }

    room = db.query(Room).filter(Room.RoomID == placement.RoomID).first()

    # שמות השותפות לאותו חדר (בלי פרטים אישיים מעבר לשם).
    roommates = []
    if room:
        rows = (
            db.query(Placement, User.Name)
            .join(VacationersCustomers, VacationersCustomers.VacationIDForCustomers == Placement.VacationersCustomersID)
            .join(User, User.UserID == VacationersCustomers.UserID)
            .filter(Placement.RoomID == room.RoomID)
            .filter(Placement.VacationersCustomersID != placement.VacationersCustomersID)
            .all()
        )
        roommates = sorted({name for _, name in rows if name})

    return {
        "room": {
            "RoomNumber": room.RoomNumber if room else None,
            "Floor": room.Floor if room else None,
            "NumberOfBeds": room.NumberOfBeds if room else None,
        },
        "Price": float(placement.Price) if placement.Price is not None else None,
        "message": "השיבוץ שלך מוכן.",
        "roommates": roommates,
        "partner_pending": partner_pending,
    }
