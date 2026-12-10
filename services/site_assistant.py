"""עוזר האתר (Claude) — עונה על שאלות על הנופשים, המלון, ההעדפות והתהליך.

התשובות מוגבלות למידע שמגיע מהמסד (נתוני המסד) — המודל לא ממציא
תאריכים, מחירים או הנחות. בלי מפתח API נותנים תשובה מיודעת מהמידע
עצמו, כך שהעוזר שימושי גם במצב "ללא מודל" — אך מסמנים זאת ללקוח.

עקרון העבודה בשאלות: קודם מזהים *על איזה נופש* שואלים (הנופש הקרוב,
נופש בשם מלון, או כללי) ואחר כך *מה* שואלים (מיקום, תאריכים, מחיר,
מיטות פנויות, העדפות). כך "כמה מיטות פנויות בחפץ חיים" לא נופל לענף
המחיר רק בגלל המילה "כמה".
"""

import re
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from bot.llm import SITE_ASSISTANT_PROMPT, llm_service
from models import (
    Hotel,
    HotelPreferences,
    Preferences,
    PreferenceTypeEnum,
    Room,
    Vacation,
    VacationersCustomers,
)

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

    rooms_by_hotel: dict[int, list[Room]] = {}
    for room in db.query(Room).all():
        rooms_by_hotel.setdefault(room.HotelID, []).append(room)

    registered_by_vacation: dict[int, int] = {}
    for row in (
        db.query(VacationersCustomers.VacationID, VacationersCustomers.VacationIDForCustomers)
        .all()
    ):
        registered_by_vacation[row[0]] = registered_by_vacation.get(row[0], 0) + 1

    preferences = []
    prices_by_hotel: dict[tuple[int, int], float] = {
        (row.HotelID, row.PreferenceID): float(row.Price)
        for row in db.query(HotelPreferences).all()
        if row.Price is not None
    }
    all_preferences = db.query(Preferences).order_by(Preferences.PreferencesID).all()
    for preference in all_preferences:
        preferences.append(
            {
                "name": PREFERENCE_HEBREW.get(preference.PreferenceType, str(preference.PreferenceType)),
                "prices": _preference_prices(db, preference.PreferencesID),
            }
        )

    def vacation_row(vacation: Vacation) -> dict[str, Any]:
        hotel = hotels.get(vacation.HotelID)
        extra_prices = {}
        for preference in all_preferences:
            price = prices_by_hotel.get((vacation.HotelID, preference.PreferencesID))
            if price is not None:
                extra_prices[
                    PREFERENCE_HEBREW.get(preference.PreferenceType, str(preference.PreferenceType))
                ] = price
        rooms = rooms_by_hotel.get(vacation.HotelID, [])
        beds = sum(room.NumberOfBeds or 0 for room in rooms) or None
        registered = registered_by_vacation.get(vacation.VacationID, 0)
        return {
            "id": vacation.VacationID,
            "from": vacation.StartV.isoformat() if vacation.StartV else None,
            "to": vacation.EndV.isoformat() if vacation.EndV else None,
            "hotel": hotel.Name if hotel else None,
            "address": hotel.Address if hotel else None,
            "kosher": bool(hotel.Kosher) if hotel else None,
            "program": vacation.Program,
            "price_per_person": float(vacation.BasicCost) if vacation.BasicCost is not None else None,
            "rooms": len(rooms),
            "floors": len({room.Floor for room in rooms if room.Floor is not None}),
            "beds": beds,
            "registered": registered,
            "remaining_beds": max(beds - registered, 0) if beds else None,
            "nights": (vacation.EndV - vacation.StartV).days
            if vacation.StartV and vacation.EndV
            else None,
            "preference_extra_prices": extra_prices,
        }

    return {
        "today": today.isoformat(),
        "nearest_vacation": vacations[0].VacationID if vacations else None,
        "vacations": [vacation_row(vacation) for vacation in vacations],
        "preferences": preferences,
        "process": [
            "בוחרות נופש בעמוד הבית",
            "עוברות לשיחה קצרה בהרשמה: פרטים, קבוצה, נגישות",
            "מדרגות העדפות (1 = הכי חשוב)",
            "מאשרות את הרישום",
            "השיבוץ לחדר מתפרסם וניתן לבדוק אותו בעמוד 'השיבוץ שלי' לפי מספר הטלפון",
        ],
        "contact": "שאלות מחירים מיוחדות, החזרי לידה ותוכניה — דרך מזכירות הנופש.",
    }


def _preference_prices(db: Session, preference_id: int) -> list[float]:
    from models import HotelPreferences  # ייבוא מקומי — הקשר מול ה-FK

    rows = db.query(HotelPreferences).filter(HotelPreferences.PreferenceID == preference_id).all()
    return [float(row.Price) for row in rows if row.Price is not None]


# ---------------------------------------------------------------------------
# עזרי ניסוח
# ---------------------------------------------------------------------------


def _squash(text: str) -> str:
    """השוואת שמות: בלי רווחים, פיסוק ומקפים — 'חפץ-חיים' = 'חפץ חיים'."""
    return re.sub(r"[\s\-'\"׳״.,!?]", "", (text or "").lower())


def _date(value: str | None) -> str:
    """2026-12-07 → 07/12/2026."""
    try:
        year, month, day = (value or "")[:10].split("-")
        return f"{day}/{month}/{year}"
    except ValueError:
        return value or ""


def _money(value: Any) -> str:
    try:
        return f"{float(value):,.0f} ₪"
    except (TypeError, ValueError):
        return ""


def _date_range(v: dict[str, Any]) -> str:
    if v.get("from") and v.get("to"):
        return f"בין {_date(v['from'])} ל-{_date(v['to'])}"
    return ""


def _headline(v: dict[str, Any], *, with_address: bool = True) -> str:
    """'בנופש ב{מלון} ({כתובת}), {תאריכים}' — הראש של כל תשובה על נופש מסוים."""
    name = v.get("hotel") or "נופש"
    # לנופש עם מלון "אורות הים" הניסוח הטבעי הוא "בנופש ב..." ולא "במלון אורות הים".
    parts = [f"בנופש ב{name}" if name.startswith("מלון") else f"ב{name}"]
    if with_address and v.get("address"):
        parts.append(f"({v['address']})")
    date_range = _date_range(v)
    if date_range:
        parts.append(date_range)
    return " ".join(parts)


def _nights_text(v: dict[str, Any]) -> str:
    return f" ל-{v['nights']} לילות" if v.get("nights") else ""


def _beds_text(v: dict[str, Any]) -> str | None:
    beds, registered = v.get("beds"), v.get("registered")
    if not beds:
        return None
    remaining = v.get("remaining_beds")
    if remaining is None:
        remaining = max(int(beds) - int(registered or 0), 0)
    if remaining <= 0:
        return f"כל {beds} המיטות תפוסות"
    return f"נותרו {remaining} מיטות פנויות מתוך {beds}"


# ---------------------------------------------------------------------------
# זיהוי הנופש שעליו שואלים
# ---------------------------------------------------------------------------

_NEAREST = re.compile(r"ה?קרוב(?:ה|ים|ות)?|הבא(?:ה|ות)?|הראשו(?:ן|נה)|מיידי")


def _match_vacation(question: str, knowledge: dict[str, Any]) -> dict[str, Any] | None:
    """מזהה על איזה נופש שואלים: שם מלון בטקסט, או 'הנופש הקרוב'."""
    q = _squash(question)
    vacations = knowledge["vacations"]
    if not vacations:
        return None

    # המלון בעל השם הארוך ביותר שמופיע בשאלה — כדי ש'אורות הים' לא ייפול על 'הים'.
    best: tuple[int, dict[str, Any]] | None = None
    for v in vacations:
        name = _squash(v.get("hotel") or "")
        if len(name) >= 3 and name in q and (best is None or len(name) > best[0]):
            best = (len(name), v)
    if best:
        return best[1]

    if _NEAREST.search(question):
        nearest_id = knowledge.get("nearest_vacation")
        for v in vacations:
            if v["id"] == nearest_id:
                return v
        return vacations[0]
    return None


# שאלות שמתייחסות לנופש אחד — כשלא נאמר שם, עונים על הנופש הקרוב.
_SPECIFIC_INTENTS = ("beds", "availability", "price", "rooms")


def _ambiguous_hotels(question: str, knowledge: dict[str, Any]) -> bool:
    """נופש עם אותו מלון בשני מועדים — בלי מועד בשאלה התשובה צריכה לחדד."""
    name = _squash((_match_vacation(question, knowledge) or {}).get("hotel") or "")
    if not name:
        return False
    same = [v for v in knowledge["vacations"] if _squash(v.get("hotel") or "") == name]
    return len(same) > 1 and not re.search(r"\d", question or "")


# ---------------------------------------------------------------------------
# תשובות ללא מודל
# ---------------------------------------------------------------------------

_HAS = {
    "beds": re.compile(r"מיטות|מיטה|מקומותפנויים|מקוםפנוי|פנויות|פנימ|נותרו|תפוס"),
    "availability": re.compile(r"פנו|אזל|מקום|מלאי|תפוס|נותר"),
    "price": re.compile(r"מחיר|עולה|עלות|תשלום|כמהעולה|כמהעולהנופש"),
    "location": re.compile(r"איפה|מיקום|כתובת|היכן|ממוקם"),
    "dates": re.compile(r"מתי|תאריכ|מועד|ימים|שבוע"),
    "nights": re.compile(r"לילות|לילה|כמהימים"),
    "rooms": re.compile(r"חדרים|חדר|קומות|קומה"),
    "kosher": re.compile(r"כשר|מטבח"),
    "program": re.compile(r"תוכני|תכנית|מהיש|פעילו|לוח"),
    "preferences": re.compile(r"העדפ|עדפות|נוף|קומה|מונגש|נגיש|דירוג"),
    "registration": re.compile(r"איךנרשמ|איךנרש|הרשמה|להירשם|תהליך|איךנרשמות"),
    "maternity": re.compile(r"החזרי|לידה"),
    "list": re.compile(r"איזה?נופשים|כלהנופשים|רשימ|מהישלכם|נופשיםפתוחים|הנופשים"),
    "greeting": re.compile(r"^(?:שלום|היי|הי|בוקרטוב|ערבטוב|צהרייםטובים)"),
    "summary": re.compile(r"^ספר|^ספרי|^תספר|^אשמחלדעת|^מידעעל|^מהיש|^מהישלך|^פרטיםעל|^אפשרלדעת"),
}


def _overview(v: dict[str, Any], *, program: bool = False) -> str:
    """תקציר של נופש אחד: מיקום, תאריכים, מחיר, מיטות וחדרים.

    program — כשהשאלה על התוכנית, היא נאמרת ראשונה כי עליה נשאלה השאלה.
    """
    parts = [_headline(v) + "."]
    text = " ".join((v.get("program") or "").split())
    if program and text:
        parts.append(f"התוכנית: {text}")
    if v.get("price_per_person") is not None:
        parts.append(f"המחיר: {_money(v['price_per_person'])} לאדם{_nights_text(v)}.")
    beds = _beds_text(v)
    if beds:
        parts.append(f"תפוסה: {beds}.")
    if v.get("rooms"):
        floors = v.get("floors") or 0
        parts.append(
            f"חדרים: {v['rooms']}" + (f" על {floors} קומות" if floors > 1 else " בקומה אחת") + "."
        )
    if v.get("kosher"):
        parts.append("מטבח כשר.")
    return " ".join(parts)


def _wants(question: str, key: str) -> bool:
    return bool(_HAS[key].search(_squash(question)))


def _answer_without_model(question: str, knowledge: dict[str, Any]) -> str:
    """תשובה ישירה מנתוני המסד כשאין מודל — לפי הנופש ולפי הכוונה בשאלה."""
    vacations = knowledge["vacations"]
    if not vacations:
        return "אין כרגע נופשים פתוחים להרשמה. אפשר להתעדכן דרך מזכירות הנופש."

    vacation = _match_vacation(question, knowledge)
    nearest = next((v for v in vacations if v["id"] == knowledge.get("nearest_vacation")), vacations[0])
    # "כמה חדרים/מיטות/עולה" בלי שם נופש — הכוונה לנופש הקרוב.
    if not vacation and any(_wants(question, key) for key in _SPECIFIC_INTENTS):
        vacation = nearest
    # "כמה לילות?" / "מה התוכנית?" בלי שם נופש — יש כמה נופשים, לכן עונים על
    # הנופש הקרוב (לילות) או נותנים את התוכניות לפי נופש, לפי סדר התאריכים.
    if not vacation and _wants(question, "nights"):
        if nearest.get("nights"):
            return f"{_headline(nearest)} — {nearest['nights']} לילות."
        return f"{_headline(nearest)}."
    if not vacation and _wants(question, "program") and not _wants(question, "list"):
        rows = [
            f"{v['hotel']} ({_date(v['from'])}): {' '.join((v.get('program') or '').split())}"
            for v in vacations[:2]
            if v.get("program")
        ]
        if rows:
            return "התוכניות: " + " | ".join(rows) + "."

    # "ספרי לי על הנופש הקרוב" / "מה יש בנופש הקרוב" / "מה עם חפץ חיים" — סקירה קצרה של נופש אחד.
    summary = vacation and not any(
        _wants(question, key)
        for key in ("location", "kosher", "dates", "preferences", "nights", "program", *_SPECIFIC_INTENTS)
    )
    if summary or _wants(question, "summary"):
        target = vacation or nearest
        return _overview(target, program=_wants(question, "program"))

    # 1. מיקום — 'הנופש הקרוב' מקבל את המלון והכתובת שלו, לא רשימה של כולם.
    if _wants(question, "location") and not _wants(question, "list"):
        target = vacation or nearest
        address = f" — ב{target['address']}" if target.get("address") else ""
        headline = _headline(target, with_address=not target.get("address"))
        if vacation:
            return f"{headline}{address}."
        if len(vacations) == 1 or _squash(vacations[0].get("hotel") or "") == _squash(
            vacations[1].get("hotel") or ""
        ):
            return f"הנופש הקרוב הוא {headline}{address}."
        others = [
            f"{v['hotel']} ({_date(v['from'])})" for v in vacations[1:4] if v.get("hotel")
        ]
        return (
            f"הנופש הקרוב הוא {headline}{address}. "
            f"בהמשך השנה: {', '.join(others)}."
        )

    if vacation:
        # 2. שאלות על נופש מסוים — תשובה עם הנתון המדויק שלו.
        if _wants(question, "beds") or _wants(question, "availability"):
            beds = _beds_text(vacation)
            if not beds:
                return (
                    f"{_headline(vacation)}: מספר המיטות והתפוסה המדויקים נמצאים אצל מזכירות הנופש."
                )
            if _ambiguous_hotels(question, knowledge):
                same = [
                    v for v in vacations
                    if _squash(v.get("hotel") or "") == _squash(vacation.get("hotel") or "")
                ]
                when = " או ".join(f"{_date(v['from'])} ({_beds_text(v)})" for v in same)
                return f"במלון {vacation['hotel']} יש יותר מנופש אחד: {when}. לאיזה מהם התכוונתם?"
            return f"{_headline(vacation)} — {beds}."
        if _wants(question, "price"):
            if vacation.get("price_per_person") is None:
                return f"{_headline(vacation)}: המחיר יפורסם על ידי מזכירות הנופש."
            extra = vacation.get("preference_extra_prices") or {}
            extras = ", ".join(
                f"{name} בתוספת {_money(price)}" for name, price in extra.items() if price
            )
            return (
                f"הנופש {_headline(vacation)}: מחיר הבסיס הוא {_money(vacation['price_per_person'])} "
                f"לאדם{_nights_text(vacation)}"
                + (f", והעדפות בתוספת: {extras}" if extras else "")
                + "."
            )
        if _wants(question, "nights"):
            if not vacation.get("nights"):
                return f"{_headline(vacation)}."
            return f"{_headline(vacation)} — {vacation['nights']} לילות."
        if _wants(question, "dates"):
            return f"{_headline(vacation)}."
        if _wants(question, "rooms"):
            floors = vacation.get("floors") or 0
            floor_text = f" על {floors} קומות" if floors > 1 else " בקומה אחת"
            return (
                f"במלון {vacation['hotel']} יש {vacation.get('rooms') or 0} חדרים{floor_text}"
                + (f", ובהם {vacation['beds']} מיטות" if vacation.get("beds") else "")
                + "."
            )
        if _wants(question, "kosher"):
            if vacation.get("kosher"):
                return f"כן, הנופש ב{vacation['hotel']} כולל מטבח כשר. פרטי הכשרות המלאים אצל מזכירות הנופש."
            return f"למלון {vacation['hotel']} לא צוינה כשרות במערכת — נשמח לבדוק במזכירות."
        if _wants(question, "program"):
            program = " ".join((vacation.get("program") or "").split())
            return f"התוכנית של הנופש ב{vacation['hotel']}: {program}" if program else (
                f"תוכנית הנופש ב{vacation['hotel']} תפורסם על ידי מזכירות הנופש."
            )
        if _wants(question, "preferences"):
            extra = vacation.get("preference_extra_prices") or {}
            if not extra:
                return f"אפשרויות ההעדפה של הנופש ב{vacation['hotel']} מוגדרות על ידי המלון."
            items = ", ".join(
                f"{name} ({_money(price)})" if price else f"{name} (ללא תוספת)"
                for name, price in extra.items()
            )
            return f"בנופש ב{vacation['hotel']} אפשרויות ההעדפה: {items}."
    elif _wants(question, "kosher"):
        # שאלה על כשרות בלי שם נופש — עונים על הנופש הקרוב.
        if nearest.get("kosher"):
            return f"כן, הנופש הקרוב {_headline(nearest, with_address=False)} כולל מטבח כשר."
        return "לנופש לא צוינה כשרות במערכת — נשמח לבדוק במזכירות."

    # 3. שאלות כלליות — סקירה של כל הנופשים.
    if _wants(question, "beds") or _wants(question, "availability"):
        rows = [f"{_headline(v)} — {_beds_text(v)}" for v in vacations if _beds_text(v)]
        if rows:
            return "מצב התפוסה: " + "; ".join(rows) + "."
        return "המלאי והתפוסה מתעדכנים עם כל הרשמה; ניתן לפנות למזכירות לבדיקת מקום מדויקת."
    if _wants(question, "price"):
        rows = [
            f"{v['hotel']} {_date(v['from'])}–{_date(v['to'])}: "
            f"{_money(v['price_per_person'])} לאדם{_nights_text(v)}"
            for v in vacations[:3]
            if v.get("price_per_person") is not None
        ]
        if not rows:
            return "אין כרגע מחיר מפורסם — נשמח לבדוק במזכירות."
        return "מחירי הבסיס לאדם — " + "; ".join(rows) + "."
    if _wants(question, "dates") or _wants(question, "list"):
        parts = [f"{_headline(v)}" for v in vacations[:3]]
        return "נופשים פתוחים כרגע: " + "; ".join(parts) + "."
    if _wants(question, "preferences"):
        if not knowledge["preferences"]:
            return "ההעדפות החדרים מוגדרות על ידי המלון."
        items = ", ".join(pref["name"] for pref in knowledge["preferences"])
        return f"אפשרויות ההעדפה במערכת: {items}. אפשרויות מדויקות ותוספות — לפי הנופש שנבחר."
    if _wants(question, "registration"):
        return "ההרשמה עצמה היא שיחה קצרה: " + " ← ".join(knowledge["process"][:4]) + "."
    if _wants(question, "maternity"):
        return "כן, יש החזרי לידה, והם מתואמים מול המלון או הקופה. פרטים במזכירות הנופש."
    if _wants(question, "greeting"):
        return (
            f"שלום! הנופש הקרוב הוא {_headline(nearest)}. אשמח לענות על תאריכים, מחיר, "
            "מיקום, העדפות ומיטות פנויות — או לעזור בהרשמה."
        )
    return (
        "אשמח לעזור. אפשר לשאול על הנופש הקרוב ועל שאר הנופשים — מיקום, תאריכים, "
        "מחיר, מיטות פנויות, העדפות וכשרות — או להתחיל הרשמה מהעמוד «הרשמה»."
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
