"""עוזר האתר (Claude) — עונה על שאלות על הנופשים, המלון, ההעדפות והתהליך.

התשובות מוגבלות למידע שמגיע מהמסד (נתוני המסד) — המודל לא ממציא
תאריכים, מחירים או הנחות. בלי מפתח API נותנים תשובה מיודעת מהמידע
עצמו, כך שהעוזר שימושי גם במצב "ללא מודל" — אך מסמנים זאת ללקוח.
"""

import re
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from bot.llm import SITE_ASSISTANT_PROMPT, llm_service
from models import Hotel, Preferences, PreferenceTypeEnum, Room, Vacation

PREFERENCE_HEBREW = {
    PreferenceTypeEnum.SEA_VIEW: "נוף לים",
    PreferenceTypeEnum.LOW_FLOOR: "קומה נמוכה",
    PreferenceTypeEnum.HIGH_FLOOR: "קומה גבוהה",
    PreferenceTypeEnum.ACCESSIBILITY: "חדר מונגש",
}


def build_knowledge(db: Session) -> dict[str, Any]:
    """כל מה שהעוזר רשאי לדעת על בריזה — קריאה אחת לכל שיחה."""
    today = date.today()
    vacations = (
        db.query(Vacation)
        .filter(Vacation.EndV >= today)
        .order_by(Vacation.StartV)
        .all()
    )
    hotels = {hotel.HotelID: hotel for hotel in db.query(Hotel).all()}
    rooms_by_hotel: dict[int, int] = {}
    for room in db.query(Room).all():
        rooms_by_hotel[room.HotelID] = rooms_by_hotel.get(room.HotelID, 0) + 1

    preferences = []
    for preference in db.query(Preferences).order_by(Preferences.PreferencesID).all():
        preferences.append(
            {
                "name": PREFERENCE_HEBREW.get(preference.PreferenceType, str(preference.PreferenceType)),
                "prices": _preference_prices(db, preference.PreferencesID),
            }
        )

    return {
        "today": today.isoformat(),
        "vacations": [
            {
                "id": vacation.VacationID,
                "from": vacation.StartV.isoformat() if vacation.StartV else None,
                "to": vacation.EndV.isoformat() if vacation.EndV else None,
                "hotel": hotels[vacation.HotelID].Name if vacation.HotelID in hotels else None,
                "address": hotels[vacation.HotelID].Address if vacation.HotelID in hotels else None,
                "kosher": bool(hotels[vacation.HotelID].Kosher) if vacation.HotelID in hotels else None,
                "program": vacation.Program,
                "price_per_person": float(vacation.BasicCost) if vacation.BasicCost is not None else None,
                "rooms": rooms_by_hotel.get(vacation.HotelID, 0),
            }
            for vacation in vacations
        ],
        "preferences": preferences,
        "process": [
            "בוחרים נופש בעמוד הבית",
            "עוברים לשיחה קצרה בהרשמה: פרטים, קבוצה, נגישות",
            "מדרגים העדפות (1 = הכי חשוב)",
            "מאשרים את הרישום",
            "השיבוץ לחדר מתפרסם וניתן לבדוק אותו בעמוד 'השיבוץ שלי' לפי מספר הטלפון",
        ],
        "contact": "שאלות מחירים מיוחדות, החזרי לידה ותוכניה — דרך מזכירות הנופש.",
    }


def _preference_prices(db: Session, preference_id: int) -> list[float]:
    from models import HotelPreferences  # ייבוא מקומי — הקשר מול ה-FK

    rows = db.query(HotelPreferences).filter(HotelPreferences.PreferenceID == preference_id).all()
    return [float(row.Price) for row in rows if row.Price is not None]


def _normalize(text: str) -> str:
    return re.sub(r"[\s\d!?.,]", "", (text or "").lower())


def _date(value: str | None) -> str:
    """2026-12-07 → 07/12/2026."""
    try:
        year, month, day = (value or "")[:10].split("-")
        return f"{day}/{month}/{year}"
    except ValueError:
        return value or ""


def _answer_without_model(question: str, knowledge: dict[str, Any]) -> str:
    """תשובה ישירה מנתוני המסד כשאין מודל — בכוונה צרה ונכונה."""
    text = _normalize(question)
    vacations = knowledge["vacations"]
    if any(token in text for token in ["מתי", "תאריך", "מועד", "מתייוצאים"]):
        if not vacations:
            return "אין כרגע נופשים פתוחים להרשמה."
        parts = [
            f"{v['hotel']} בין {_date(v['from'])} ל-{_date(v['to'])}"
            for v in vacations[:3]
            if v["from"] and v["to"]
        ]
        return "נופשים פתוחים כרגע: " + "; ".join(parts) + "."
    if any(token in text for token in ["איפה", "מיקום", "מלון", "כתובת", "היכן"]):
        if not vacations:
            return "אין כרגע נופשים פתוחים."
        vacation = vacations[0]
        return f"הנופש הקרוב מתקיים ב{vacation['hotel']} ({vacation['address']})."
    if any(token in text for token in ["מחיר", "עולה", "העלות", "כמה"]):
        prices = [v["price_per_person"] for v in vacations if v["price_per_person"] is not None]
        if not prices:
            return "אין כרגע מחיר מפורסם — נשמח לבדוק במזכירות."
        low, high = min(prices), max(prices)
        span = f"{low:.0f} ₪" if low == high else f"{low:.0f}–{high:.0f} ₪"
        prefs = ", ".join(
            f"{p['name']}" for p in knowledge["preferences"]
        )
        return f"מחיר הבסיס לאדם הוא {span}. העדפות כמו {prefs} עשויות להוסיף תוספת לפי מחירון המלון."
    if any(token in text for token in ["העדפ", "נוף", "קומה", "מונגש", "נגיש"]):
        if not knowledge["preferences"]:
            return "העדפות החדרים מוגדרות על ידי המלון."
        return "ההעדפות האפשריות: " + ", ".join(p["name"] for p in knowledge["preferences"]) + "."
    if any(token in text for token in ["איךנרשמ", "איךנרש", "הרשמה", "להירשם"]):
        return "ההרשמה בשיחה קצרה: " + " ← ".join(knowledge["process"][:4]) + "."
    return (
        "אני עוזר/ת האתר של בריזה. אפשר לשאול על תאריכים, המלון, מחירים, העדפות וחדרים מונגשים, "
        "או להתחיל הרשמה מהעמוד 'הרשמה'."
    )


def site_assistant_reply(db: Session, question: str, history: list[dict[str, str]] | None = None) -> dict[str, Any]:
    knowledge = build_knowledge(db)
    limited_history = [
        {"role": item.get("role"), "content": str(item.get("content", ""))[:1000]}
        for item in (history or [])[-6:]
        if item.get("role") in {"user", "assistant"} and item.get("content")
    ]
    payload = {"נתוני בריזה": knowledge, "היסטוריית שיחה": limited_history, "שאלה": question}
    result = llm_service.reply(
        user_message=question,
        context=payload,
        system_prompt=SITE_ASSISTANT_PROMPT,
    )
    if not result.live:
        return {
            "reply": _answer_without_model(question, knowledge),
            "live": False,
            "provider": result.provider,
        }
    return {"reply": result.text, "live": True, "provider": result.provider}
