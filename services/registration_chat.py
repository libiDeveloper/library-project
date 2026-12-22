"""שיחת ההרשמה בצ'אט — הודעה חופשית אחת, והזרימה מתקדמת מאחורי הקלעים.

הזרימה הקיימת (bot.flow + BotController) היא מקור האמת: כל תשובה נשמרת
במסד וכל שדה נבדק בבדיקות השדה שלה. המודול הזה מקל על הלקוח:

1. הודעה ראשונה (בלי session_id) יוצרת שיחה; טלפון שזוהה בהודעה נשמר.
2. הודעה חופשית ("שרה כהן, sarah@example.com, לא צריכה מונגש") מועברת
   לחילוץ מובנה (Claude), והערכים שזוהו נשלחים לשאלות הזרימה לפי הסדר.
3. תשובה קצרה נשלחת לשאלה שעל המסך. אם יש זיהוי מקומי — מהיר ובלי מודל.
4. מה שלא זוהה כשדה, או נוסח כשאלה — נענה לפי ההקשר של השיחה.

התשובה היא רשימת הודעות להצגה + השאלה הנוכחית, כך שהלקוח לא מנהל
את סדר השאלות בעצמו.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from bot.bot import build_bot_context
from bot.flow import QUESTIONS, get_question, handle_answer, next_question
from bot.llm import llm_service
from bot.parser import (
    detect_group_intent,
    normalize_phone,
    parse_partner_request,
    parse_phone,
    parse_preferences_priorities,
    parse_yes_no,
)
from bot.validation import is_valid_email
from models import (
    BotSession,
    CustomerPreferences,
    Group,
    Hotel,
    HotelPreferences,
    PartnerRequestStatus,
    Preferences,
    Room,
    User,
    Vacation,
    VacationersCustomers,
)
from services import partner_pairing
from services.registration_extraction import extract_fields, looks_like_free_text_answer
from services.repository.bot_session_repository import BotSessionRepository
from services.repository.user_repository import UserRepository, normalize_phone
from services.site_assistant import PREFERENCE_HEBREW

# ההעדפות שמוצעות כברירת מחדל בכיבולים (כשאין העדפות מהמסד).
DEFAULT_PREFERENCE_NAMES = ["נוף לים", "קומה נמוכה", "חדר מונגש"]

# התשובות הקצרות של INLINE — מדויקות וסטיות מפני עיכוב של קריאת מודל.
INLINE_ANSWERS = {
    "QUESTION_REGISTRATION_TYPE": ["יחידנית", "חלק מקבוצה", "מנהלת קבוצה"],
    "QUESTION_ACCESSIBILITY": ["כן", "כן, צריכה חדר מונגש", "לא", "לא צריכה"],
    "QUESTION_GROUP_PAYMENT": ["כן, תשלום מרוכז", "לא, כל אחת משלמת לעצמה"],
    "QUESTION_PARTNER_REQUEST": ["לא"],
    "QUESTION_PREFERENCE_PRIORITY": [f"{name} 1" for name in DEFAULT_PREFERENCE_NAMES],
    "QUESTION_FINAL_CONFIRMATION": ["כן, מאשרת", "לא"],
    # הצעת שליחת בקשה לשותפה רשומה שלא ביקשה בחזרה.
    "PARTNER_INVITE": ["כן, שלחי בקשה", "לא, בלי בקשה"],
}

# שדות שממלאים מראש ממה שכבר ידוע על הנופשת.
QUESTION_FACTS = {"QUESTION_NAME": "name", "QUESTION_EMAIL": "email"}
# תשובות כן/לא קצרות — אין בהן שם, גם כשהן מגיעות לשאלה פתוחה.
NO_ANSWER_PHRASES = {"לא", "כן", "לא.", "כן.", "לא, תודה", "כן, תודה"}

_PREFERENCE_QUESTION_ID = "QUESTION_PREFERENCE_PRIORITY"
# "אין העדפות" שנכתבה בזמן שאלת השותפות היא עדיין תשובה להעדפות.
_NO_PREFERENCE_WORDS = {"אין", "אין לי", "אין העדפות", "אין לי העדפות", "בלי העדפות", "לא"}

# שמות סוגי הרישום כפי שהם מוצגים לנופשת.
REGISTRATION_TYPES = {
    "individual": "כיחידנית",
    "group_member": "כחלק מקבוצה",
    "group_manager": "כמנהלת קבוצה",
}


def _assistant(text: str, ask: str | None = None) -> dict:
    return {"role": "assistant", "text": text, "ask": ask}


def _public_session(session: dict) -> dict:
    return {
        "SessionID": session["SessionID"],
        "VacationID": session.get("VacationID"),
        "Phone": session.get("Phone"),
        "Status": session.get("Status"),
        "CurrentQuestionID": session.get("CurrentQuestionID"),
    }


def _vacation_info(db: Session, vacation_id: int | None) -> tuple[dict, list[str]]:
    """המידע העובדתי על הנופש שנבחר — כל מה שהמודל רשאי לומר עליו."""
    if not vacation_id:
        return {}, []
    vacation = db.query(Vacation).filter(Vacation.VacationID == vacation_id).first()
    if not vacation:
        return {}, []
    hotel = db.query(Hotel).filter(Hotel.HotelID == vacation.HotelID).first()
    hotel_info = (
        {"name": hotel.Name, "address": hotel.Address, "kosher": bool(hotel.Kosher)}
        if hotel
        else {}
    )
    preferences = db.query(Preferences).order_by(Preferences.PreferencesID).all()
    preference_names = [
        PREFERENCE_HEBREW.get(preference.PreferenceType, str(preference.PreferenceType))
        for preference in preferences
    ]

    rooms = db.query(Room).filter(Room.HotelID == vacation.HotelID).all()
    floors = sorted({room.Floor for room in rooms if room.Floor is not None})
    beds_by_floor: dict[int, int] = {}
    for room in rooms:
        if room.Floor is not None:
            beds_by_floor[room.Floor] = beds_by_floor.get(room.Floor, 0) + (room.NumberOfBeds or 0)

    prices = {
        row.PreferenceID: float(row.Price)
        for row in db.query(HotelPreferences).filter(HotelPreferences.HotelID == vacation.HotelID).all()
        if row.Price is not None
    }
    preference_inventory = [
        {
            "name": PREFERENCE_HEBREW.get(preference.PreferenceType, str(preference.PreferenceType)),
            "extra_price": prices.get(preference.PreferencesID),
        }
        for preference in preferences
    ]

    registered = (
        db.query(VacationersCustomers)
        .filter(VacationersCustomers.VacationID == vacation.VacationID)
        .count()
    )
    groups = [
        {"name": group.GroupName, "participants": group.NumberofParticipants}
        for group in db.query(Group).filter(Group.VacationID == vacation.VacationID).all()
        if group.GroupName
    ]

    info = {
        "title": vacation.Program,
        "hotel": hotel_info,
        "program": vacation.Program,
        "start_date": vacation.StartV.isoformat() if vacation.StartV else None,
        "end_date": vacation.EndV.isoformat() if vacation.EndV else None,
        "nights": (vacation.EndV - vacation.StartV).days if vacation.StartV and vacation.EndV else None,
        "price_per_person": float(vacation.BasicCost) if vacation.BasicCost is not None else None,
        "rooms": {
            "total": len(rooms),
            "floors": floors,
            "beds_by_floor": {str(floor): beds for floor, beds in sorted(beds_by_floor.items())},
        },
        "registered": registered,
        "beds": sum(beds_by_floor.values()) or None,
        "groups": groups,
        "preference_inventory": preference_inventory,
    }
    return info, preference_names


def _israeli_date(value: str | None) -> str:
    """2026-12-07 → 07/12/2026."""
    if not value or len(value) < 10:
        return value or ""
    try:
        year, month, day = value[:10].split("-")
        return f"{day}/{month}/{year}"
    except ValueError:
        return value


def _known(session: dict) -> dict:
    known = {}
    for answer in session.get("answers") or []:
        if not isinstance(answer, dict):
            continue
        value = answer.get("ParsedValue")
        if value not in (None, "", {}, []):
            known[answer.get("QuestionID")] = value
    return known


def _answered_ids(session: dict) -> set[str]:
    return {
        answer.get("QuestionID")
        for answer in session.get("answers") or []
        if isinstance(answer, dict)
    }


def _registration_type(session: dict) -> str | None:
    for answer in reversed(session.get("answers") or []):
        if isinstance(answer, dict) and answer.get("QuestionID") == "QUESTION_REGISTRATION_TYPE":
            return answer.get("ParsedValue")
    return None


def _is_allowed(question: dict, registration_type: str | None) -> bool:
    only_for = question.get("only_for")
    return not only_for or only_for == registration_type


def _chosen_preferences(db: Session, session: dict) -> list[dict]:
    """ההעדפות שכבר דורגו בשיחה הזו — מה שהמודל רשאי להזכיר."""
    known = _known(session)
    priorities_text = known.get("QUESTION_PREFERENCE_PRIORITY")
    if isinstance(priorities_text, dict):
        priorities = priorities_text
    elif isinstance(priorities_text, str):
        from bot.parser import parse_preferences_priorities

        priorities = parse_preferences_priorities(priorities_text)
    else:
        priorities = {}
    if not priorities:
        return []
    preferred = {
        preference.PreferencesID: PREFERENCE_HEBREW.get(
            preference.PreferenceType, str(preference.PreferenceType)
        )
        for preference in db.query(Preferences).all()
    }
    return [
        {"name": preferred.get(code, code), "rank": rank}
        for code, rank in sorted(priorities.items(), key=lambda item: item[1])
    ]


def _context(db: Session, session: dict) -> dict:
    vacation_info, _ = _vacation_info(db, session.get("VacationID"))

    # שאלה המזכירה נופש אחר ("ושל חפץ חיים?") — מוסיפים את רשימת הנופשים
    # הפתוחים, כדי שהתשובה תוכל להתייחס לנופש שהתבקש ולא רק לנופש הנוכחי.
    other_vacations = [
        {
            "id": other.VacationID,
            "hotel": hotel.Name if hotel else None,
            "start_date": other.StartV.isoformat() if other.StartV else None,
            "end_date": other.EndV.isoformat() if other.EndV else None,
            "price_per_person": float(other.BasicCost) if other.BasicCost is not None else None,
        }
        for other in db.query(Vacation).filter(Vacation.EndV >= date.today()).order_by(Vacation.StartV).all()
        for hotel in [db.query(Hotel).filter(Hotel.HotelID == other.HotelID).first()]
        if other.VacationID != session.get("VacationID")
    ]
    if other_vacations:
        vacation_info = {**vacation_info, "other_vacations": other_vacations}

    current = get_question(session.get("CurrentQuestionID"))
    known = _known(session)
    required = {
        question["id"]: question.get("type")
        for question in QUESTIONS
        if question.get("required") and _is_allowed(question, _registration_type(session))
    }
    missing_fields = [
        field_type for question_id, field_type in required.items() if question_id not in known
    ]
    return build_bot_context(
        session_id=session.get("SessionID"),
        phone=session.get("Phone"),
        registration_type=_registration_type(session),
        vacation=vacation_info,
        hotel=vacation_info.get("hotel") or {},
        current_question=current,
        next_question=current,
        preference_inventory=vacation_info.get("preference_inventory") or [],
        db_answers={
            "maternity": "יש החזרים, אך הדבר צריך להיות מתואם מול המלון או הקופה ולא דרכנו.",
            "babies": "אנחנו מעדיפים שלא, אבל יש אפשרות בתוספת תשלום, ואין כניסה לאולם עם תינוקות. קיימת שמרטפיה.",
            "accessibility": "יש חדרים מונגשים לבחירה.",
            "program": "אפשר לשלוח תוכניה לכתובת מייל.",
            "price_note": "מחיר הבסיס לאדם, לפני תוספות העדפות.",
        },
        missing_required_fields=missing_fields,
        chosen_preferences=_chosen_preferences(db, session),
    )


_HOTEL_QUESTION = re.compile(
    r"מלון|כתובת|איפה|מתי|תאריכ|מחיר|עולה|עלות|כמה|חדר|מיטות|קומה|לילה|לילות|"
    r"העדפ|עדפות|נוף|מונגש|נגיש|כשר|כשרות|מטבח|תוכני|תוכנית|מקום פנוי|פנוי|"
    # שאלות המשך על נופש אחר ("ושל חפץ חיים?", "ומה עם השני?") או ניסוח שאלה.
    r"^(?:ו?מה(?:\s+עם)?|ו?של|ו?איך|ו?למה|ו?גם)\s*|האם|^\s*ספר"
)


def _other_vacation(text: str, vacation: dict) -> dict | None:
    """נופש אחר שהוזכר בשאלה ("ושל חפץ חיים?") — לפי שם המלון או 'השני'."""
    others = vacation.get("other_vacations") or []
    for other in others:
        name = (other.get("hotel") or "").strip()
        if name and name in (text or ""):
            return other
    if others and re.search(r"השני|האחר", text or ""):
        return others[0]
    return None


def _looks_like_hotel_question(message: str) -> bool:
    """שאלה על הנופש עצמו (מלון, תאריכים, מחיר, חדרים, העדפות) — ולא תשובת טופס."""
    text = (message or "").strip()
    if not text:
        return False
    # משפט פותח בפרטים אישיים ("שמי…", "אני רוצה להירשם…") אינו שאלה.
    if re.search(r"^(אני|שמי|השם שלי|קוראים לי)\s", text):
        return False
    if not _HOTEL_QUESTION.search(text):
        return False
    # "נוף לים 1" — דירוג העדפה, לא שאלה.
    if parse_preferences_priorities(text) and len(text.split()) <= 3:
        return False
    return (
        text.endswith("?")
        or len(text.split()) <= 6
        or bool(re.search(r"^(איפה|מתי|כמה|מה|איזה|יש|האם|ספר|ספרי|ו?של|ו?ומה)\b", text))
        or bool(re.search(r"\b(מלון|תאריך|תאריכים|מחיר|לילות)\b", text))
    )


def _partner_answer(message: str) -> str | None:
    """'לא' = אין בקשה; אחרת מחזיר טלפון מנורמל (או None)."""
    text = (message or "").strip().strip(".!,")
    if text in {"לא", "אין", "לא תודה", "ללא", 'לא צריכה', "לא רוצה"}:
        return "לא"
    phone = parse_phone(text)
    return normalize_phone(phone) if phone else None


def _inline_value(question_id: str, message: str) -> str | None:
    """המרת בחירה מרשימת הכיבולים לנוסח שהזרימה מזהה בבירור."""
    text = (message or "").strip()
    if question_id == "QUESTION_ACCESSIBILITY":
        answer = parse_yes_no(text)
        if answer is True:
            return "כן, צריכה חדר מונגש"
        if answer is False:
            return "לא, לא צריכה"
    if question_id == "QUESTION_GROUP_PAYMENT":
        answer = parse_yes_no(text)
        if answer is True:
            return "כן"
        if answer is False:
            return "לא"
    if question_id == "QUESTION_FINAL_CONFIRMATION":
        answer = parse_yes_no(text)
        if answer is True:
            return "כן"
        if answer is False:
            return "לא"
    if question_id == "QUESTION_PARTNER_REQUEST":
        return _partner_answer(text)
    return text


_NAME_PATTERN = re.compile(r"^[א-ת][א-ת'\"־\- ]{1,58}$")
_NAME_LABEL = re.compile(r"^(?:שמי|השם שלי|שם|שם מלא|קוראים לי|אני)\s*[:\-]?\s*", re.IGNORECASE)
_ACCESSIBILITY_WORD = re.compile(r"מונגש|נגיש", re.IGNORECASE)
_PREFERENCE_ITEM = re.compile(r"([א-ת][א-ת ]{1,30}?)\s*[-–:]?\s*(\d{1,2})\s*$")


def _parse_name(text: str) -> str | None:
    """שם פרטי + משפחה בעברית (עם רווח, מקף או גרש), בלי ספרות וסימני שאלה."""
    candidate = _NAME_LABEL.sub("", (text or "").strip()).strip(" .,!")
    if "?" in candidate or any(ch.isdigit() for ch in candidate):
        return None
    if not _NAME_PATTERN.fullmatch(candidate):
        return None
    if len(candidate.split()) > 5:
        return None
    return candidate


def _local_fields(message: str, known: dict, preference_names: list[str]) -> dict:
    """פירוש מקומי של הודעה חופשית כשיש כמה פרטים בהודעה אחת (בלי מודל).

    מחזיר רק שדות שלא נענו עדיין, ולעולם לא שם כשההודעה נראית כמו שאלה.
    """
    text = (message or "").strip()
    if not text:
        return {}
    # שאלה על הנופש אינה תשובת טופס — לא נגזור ממנה שם או נגישות.
    if _looks_like_hotel_question(text):
        return {}
    fields: dict[str, str] = {}
    if text in NO_ANSWER_PHRASES:
        # "לא" בתשובה לחילוץ חופשי אינו שם — רק שאלה שדורשת כן/לא מקבלת אותו.
        return {}

    def put(question_id: str, value: str | None) -> None:
        if value and question_id not in known and question_id not in fields:
            fields[question_id] = value

    if is_valid_email(text):
        email = text
    else:
        email_match = re.search(r"[^\s,;]+@[^\s,;]+\.[^\s,;]{2,}", text)
        email = email_match.group(0) if email_match and is_valid_email(email_match.group(0)) else None
    put("QUESTION_EMAIL", email)
    if email:
        text = text.replace(email, " ")

    intent = detect_group_intent(text)
    if intent:
        put("QUESTION_REGISTRATION_TYPE", intent)
        text = re.sub(r"יחידנית|יחיד|חלק מקבוצה|מנהלת קבוצה|מנהלת|קבוצה", " ", text)
    elif re.search(r"קבוצה", text):
        put("QUESTION_REGISTRATION_TYPE", "חלק מקבוצה")
        text = re.sub(r"קבוצה", " ", text)

    if _ACCESSIBILITY_WORD.search(text):
        put(
            "QUESTION_ACCESSIBILITY",
            "כן, צריכה חדר מונגש" if parse_yes_no(text) is not False else "לא, לא צריכה",
        )
        text = re.sub(r"(?:לא |כן,?\s*)?(?:צר(?:י(?:כה|ך)|יכה)|זקוקה|זקוק)?\s*ל?(?:חדר\s+)?(?:מונגש|נגיש)\S*", " ", text)

    phone = parse_phone(text)
    if phone:
        put("QUESTION_WELCOME", phone)
        text = re.sub(r"[\d\-+() ]{9,}", " ", text)

    # העדפות: "נוף לים 1, קומה גבוהה 2"
    if "QUESTION_PREFERENCE_PRIORITY" not in known:
        ranked = []
        for part in re.split(r"[,;\n]", text):
            match = _PREFERENCE_ITEM.search(part.strip())
            if not match:
                continue
            name, rank = match.group(1).strip(), match.group(2)
            matched = next((known_name for known_name in preference_names if known_name in name or name in known_name), None)
            if matched and f"{matched} {rank}" not in ranked:
                ranked.append(f"{matched} {rank}")
            if match:
                text = text.replace(part, " ")
        if ranked:
            put("QUESTION_PREFERENCE_PRIORITY", ", ".join(ranked))

    # שם — רק כשלכל השאר לא נותר טקסט משמעותי (כדי לא לקחת מילה משאלה).
    leftover = "".join(re.split(r"[,;\n]", text)).strip(" .,!:;")
    leftover = re.sub(r"^אני\s+(?:רוצה|מבקשת|מבקש|צריכה|צריך)\b.*$", "", leftover).strip(" .,!:;")
    if len(leftover) >= 2 and not text.strip().endswith("?"):
        put("QUESTION_NAME", _parse_name(leftover))

    return fields


def _direct_field(question: dict | None, message: str) -> str | None:
    """ערכי שדה ברורים שבהם אפשר להשתמש לשאלה הנוכחית בלי מודל."""
    if not question:
        return None
    question_id = question["id"]
    text = (message or "").strip()

    if question_id == "QUESTION_WELCOME" and parse_phone(text):
        return text
    if question_id == "QUESTION_REGISTRATION_TYPE":
        # הודעה קצרה בלבד — משפט ארוך מועבר לחילוץ שדות מרובים.
        return detect_group_intent(text) if len(text.split()) <= 4 else None
    if question_id in {"QUESTION_ACCESSIBILITY", "QUESTION_GROUP_PAYMENT", "QUESTION_FINAL_CONFIRMATION"}:
        if parse_yes_no(text) is None:
            return None
        return _inline_value(question_id, text)
    if question_id == "QUESTION_PARTNER_REQUEST":
        return _partner_answer(text)
    if question_id == "QUESTION_NAME":
        # "אני רוצה חדר מונגש" בזמן שאלת השם — בקשת נגישות, לא שם.
        if _ACCESSIBILITY_WORD.search(text) and re.search(r"רוצה|צריכ|זקוק|מבקש", text):
            return None
        return _parse_name(text)
    if question_id == "QUESTION_EMAIL":
        return text if is_valid_email(text) else None
    if question_id == "QUESTION_GROUP_SIZE":
        match = re.fullmatch(r"\s*(\d{1,3})\s*", text)
        return match.group(1) if match else None
    if question_id == _PREFERENCE_QUESTION_ID:
        # "נוף לים 1" או "נוף לים 1, קומה גבוהה 2" — נוסח שהזרימה מפרשת בעצמה.
        if parse_preferences_priorities(text):
            return text
        # "אני רוצה חדר מונגש" — בקשת העדפה בלי דירוג; הזרימה תמדרג אותה ראשונה.
        if _ACCESSIBILITY_WORD.search(text) and re.search(r"רוצה|צריכ|זקוק|מבקש", text):
            return "חדר מונגש 1"
        # "אין העדפות" / "לא": ההעדפות אופציונליות — ממשיכים לשאלת השותפות.
        return "לא" if text in _NO_PREFERENCE_WORDS else None
    # "אין העדפות" / "אין חברה": השלילה כאן שייכת להעדפות ולא למספר הטלפון,
    # ולכן מתחילים לפרש את ההודעה מהשאלה שלפניה — "אין" לא ייקרא כטלפון.
    if question_id == "QUESTION_PARTNER_REQUEST" and text in _NO_PREFERENCE_WORDS:
        return _PREFERENCE_QUESTION_ID
    return None


def _forward(db: Session, session: dict, question_id: str, answer_text: str) -> bool:
    """שולח תשובה אחת לזרימה הקיימת (handle_answer). מחזיר אם התקדמה."""
    registration_type = _registration_type(session)
    flow_answer = answer_text
    if question_id == "QUESTION_REGISTRATION_TYPE":
        # אפשר להגיע לכאן עם התווית ("individual") או עם מילות המשתמש.
        label = answer_text if answer_text in {"individual", "group_member", "group_manager"} else None
        registration_type = label or detect_group_intent(answer_text)
        flow_answer = registration_type or answer_text
    parse_result = handle_answer(question_id, flow_answer, registration_type)
    parsed_value = parse_result.get("parsed")
    if question_id == "QUESTION_REGISTRATION_TYPE" and parsed_value is None and registration_type:
        parsed_value = registration_type

    if question_id == "QUESTION_NAME" and not (parsed_value or "").strip():
        return False
    if question_id == "QUESTION_WELCOME":
        # הזרימה שומרת dict {"phone": ...} — הזהות היא מספר הטלפון הקודם.
        phone = (parsed_value or {}).get("phone")
        existing = next(
            (
                item.get("AnswerText")
                for item in session.get("answers") or []
                if isinstance(item, dict) and item.get("QuestionID") == "QUESTION_WELCOME"
            ),
            None,
        )
        if not phone or phone == existing:
            return False
    elif question_id == "QUESTION_EMAIL":
        if not is_valid_email(parsed_value or ""):
            return False
    elif question_id == "QUESTION_REGISTRATION_TYPE":
        # הזרימה מחזירה parsed=None כש-detection כבר בוצעה; סומכים על בדיקת
        # התווית המפורשת של _forward לפני הקריאה.
        if parsed_value not in {
            "individual",
            "group_member",
            "group_manager",
            "יחידנית",
            "חלק מקבוצה",
            "מנהלת קבוצה",
        }:
            return False
    elif question_id == _PREFERENCE_QUESTION_ID:
        # "לא" מסמן "אין העדפות" — אין ערך לפרסר, אבל השאלה נחשבת שנענתה.
        if flow_answer == "לא":
            parsed_value = "לא"
        elif not parsed_value:
            return False
    elif question_id == "QUESTION_PARTNER_REQUEST":
        if flow_answer == "לא":
            parsed_value = "לא"
        elif not parsed_value:
            return False
    elif parsed_value in (None, {}, []):
        return False

    next_info = parse_result.get("next_question")
    next_id = next_info["id"] if isinstance(next_info, dict) else next_info

    answers = session.get("answers") or []
    answer_ids = [
        item.get("AnswerID")
        for item in answers
        if isinstance(item, dict) and isinstance(item.get("AnswerID"), int)
    ]
    answers.append(
        {
            "AnswerID": max(answer_ids, default=0) + 1,
            "SessionID": session["SessionID"],
            "QuestionID": question_id,
            "AnswerText": answer_text,
            "ParsedValue": parsed_value,
            "IsFinal": question_id == "QUESTION_FINAL_CONFIRMATION" and parsed_value is True,
            "CreatedAt": datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )
    session["answers"] = answers

    if next_id is None or next_id in {"QUESTION_COMPLETE", "COMPLETED"}:
        session["Status"] = "COMPLETED"
        session["CurrentQuestionID"] = "QUESTION_COMPLETE"
        session["_completed"] = True
    else:
        session["CurrentQuestionID"] = next_id
        # תשובה חדשה לשאלה שנשאלה שוב (למשל אישור סופי אחרי "לא") — מרעננים
        # את הדגל כדי שלא ייגרר מהתשובה הקודמת.
        session.pop("_completed", None)
    session["UpdatedAt"] = datetime.now(timezone.utc).replace(tzinfo=None)
    BotSessionRepository(db).save(session)

    if question_id == "QUESTION_PARTNER_REQUEST" and session.get("UserID"):
        # הבקשה נרשמת כבר כאן (לא רק באישור הסופי), כדי שהסבר "החברה טרם
        # ביקשה אותך" יוצג מיד, עם ההצעה לשלוח לה בקשה.
        _record_partner(db, session)
    return True


def _not_understood(question: dict | None) -> str:
    if not question:
        return "לא הצלחתי להבין. אפשר לנסח שוב?"
    hints = {
        "QUESTION_WELCOME": "למשל: 050-1234567",
        "QUESTION_REGISTRATION_TYPE": "למשל: יחידנית / חלק מקבוצה / מנהלת קבוצה",
        "QUESTION_EMAIL": "למשל: name@example.com",
        "QUESTION_ACCESSIBILITY": "כתבו כן או לא",
        "QUESTION_PREFERENCE_PRIORITY": "למשל: נוף לים 1, קומה נמוכה 2",
        "QUESTION_PARTNER_REQUEST": "כתבו את מספר הטלפון של החברה, או 'לא'",
    }
    hint = hints.get(question["id"], "")
    return f"לא הצלחתי לזהות את התשובה לשאלה הנוכחית. {hint + '.' if hint else ''}".strip()


def _past_registrations(db: Session, phone: str) -> list[dict]:
    """שיחות רישום קודמות של אותו מספר טלפון — מהחדשה לישנה.

    גם שיחות מלפני שמירת הטלפון בשלב הטלפון (Phone ריק) נמצאות לפי התשובה עצמה.
    """
    wanted = normalize_phone(phone)
    if not wanted:
        return []
    found: list[dict] = []
    for row in db.query(BotSession).order_by(BotSession.UpdatedAt.desc()).all():
        if row.Status != "COMPLETED":
            continue
        session = BotSessionRepository(db).get(row.SessionID)
        if not session:
            continue
        answered = (_known(session).get("QUESTION_WELCOME") or {}).get("phone")
        if normalize_phone(row.Phone) == wanted or normalize_phone(answered) == wanted:
            found.append(session)
    return found


def _known_identity(db: Session, session: dict) -> dict | None:
    """מה שכבר ידוע על הנופשת: שם, מייל וסוג ההרשמה לפי הטלפון."""
    if session.get("_identity"):
        # רשומות שנשמרו לפני איחוד "האם זוהתה כחוזרת" תחת _meta.
        if session.get("_welcome_back") is None:
            session["_welcome_back"] = True
        return session["_identity"]
    user = UserRepository(db).get_by_phone(session.get("Phone") or "")
    if user and not session.get("UserID"):
        session["UserID"] = user.UserID

    name = (user.Name if user else "") or ""
    email = (user.Email if user else "") or ""
    registration_type = None
    for past in _past_registrations(db, session.get("Phone") or ""):
        known = _known(past)
        name = name or (known.get("QUESTION_NAME") or "")
        email = email or (known.get("QUESTION_EMAIL") or "")
        registration_type = registration_type or _registration_type(past)
        if name and email:
            break

    if not (name or email or registration_type):
        return None
    session["_identity"] = {"name": name, "email": email, "registration_type": registration_type}
    return session["_identity"]


def _returning_greeting(
    user: User | None,
    past: list[dict],
    *,
    current_vacation_id: int | None,
    hotel: str | None,
    vacation_label: str | None,
) -> dict:
    """הודעת 'ברוכה השבה' — מחמיאה כשהטלפון מוכר, גם בלי רישום קודם."""
    lines = ["שמחה לראותך שוב! אני מזהה אותך לפי מספר הטלפון."]

    if past:
        latest = past[0]
        label = REGISTRATION_TYPES.get(_registration_type(latest) or "", "")
        detail = f"כבר נרשמת בעבר{' ' + label if label else ''}"
        if vacation_label:
            detail += f" ({vacation_label})"
        lines.append(detail + ".")
        if current_vacation_id and latest.get("VacationID") == current_vacation_id:
            lines.append("הרישום הקיים לנופש הזה שמור אצלנו, ואפשר להשלים אותו.")
        elif hotel:
            lines.append(f"לנופש הזה אפשר להירשם עכשיו — רישום חדש אצלנו ב{hotel}.")
        lines.append(
            "השם והמייל שלך שמורים, אז לא אשאל אותם שוב — אפשר לכתוב לי אותם אם משהו השתנה."
        )
    elif user and user.Name:
        lines.append(f"השם ששמור אצלנו: {user.Name}.")
    return _assistant(" ".join(lines))


def _register_in_db(db: Session, session: dict) -> None:
    """יוצר או משלים את רשומת הנרשמת במסד בסיום ההרשמה.

    הטלפון מזהה את הנופשת; רישום חוזר לאותו נופש מעדכן שדות חסרים בלבד
    (המייל ייחודי, ולכן לא מחליפים אותו בשקט).
    """
    known = _known(session)
    phone = normalize_phone(session.get("Phone"))
    name = (known.get("QUESTION_NAME") or "").strip()
    email = (known.get("QUESTION_EMAIL") or "").strip()
    vacation_id = session.get("VacationID")
    if not phone or len(phone) < 9 or not name or not vacation_id:
        return

    repository = UserRepository(db)
    user = repository.get_by_id(session["UserID"]) if session.get("UserID") else None
    if user and normalize_phone(user.Phone) != phone:
        user = None
    user = user or repository.get_by_phone(phone)

    if not user:
        email_taken = db.query(User).filter(User.Email == email).first() if email else None
        if email and email_taken:
            raise HTTPException(
                status_code=409,
                detail="כתובת המייל הזו כבר רשומה במערכת עם מספר טלפון אחר. אפשר לפנות אלינו ונעדכן.",
            )
        user = User(Name=name, Phone=phone, Email=email or None, Credit=0)
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        if not user.Name:
            user.Name = name
        if not user.Email and email:
            user.Email = email
        elif email and user.Email != email:
            # נופשת חוזרת שכתבה מייל אחר — מעדכנים, אלא אם המייל שייך למישהו אחר.
            taken = db.query(User).filter(User.Email == email, User.UserID != user.UserID).first()
            if taken:
                raise HTTPException(
                    status_code=409,
                    detail="כתובת המייל הזו כבר רשומה במערכת עם מספר טלפון אחר. אפשר לפנות אלינו ונעדכן.",
                )
            user.Email = email
        db.commit()

    session["UserID"] = user.UserID
    registration_type = _registration_type(session)
    members = None
    if registration_type == "group_manager" and user.group_admin:
        members = user.group_admin.NumberofParticipants
    elif registration_type == "group_member":
        members = 1

    existing = (
        db.query(VacationersCustomers)
        .filter(
            VacationersCustomers.UserID == user.UserID,
            VacationersCustomers.VacationID == vacation_id,
        )
        .first()
    )
    if not existing:
        db.add(
            VacationersCustomers(
                UserID=user.UserID,
                VacationID=vacation_id,
                UpdateDate=date.today(),
                GroupMemberNumber=members,
            )
        )
        db.commit()
    elif members is not None and existing.GroupMemberNumber != members:
        existing.GroupMemberNumber = members
        db.commit()
    repository.update(user)


def _partner_phone(session: dict) -> str:
    """הטלפון של השותפה כפי שנרשם בשאלת השותפות (מנורמל), או ריק."""
    value = _known(session).get("QUESTION_PARTNER_REQUEST")
    if isinstance(value, dict):
        value = value.get("phone")
    return normalize_phone(value) or ""


def _partner_only(fields: dict) -> bool:
    """האם כל מה שמולא בתור הנוכחי הוא תשובת השותפות (ואז מחזירים רגיל)."""
    return bool(fields) and set(fields) == {"QUESTION_PARTNER_REQUEST"}


def _record_partner(db: Session, session: dict) -> list[dict]:
    """רושמת את בקשת השותפות של הרישום — ומחזירה הודעות לנופשת.

    - שתיכן ביקשתן זו את זו → השותפות נשמרת לשיבוץ.
    - היא לא ביקשה אותך → מוצעת שליחת בקשה (כפתור בצ'אט).
    - היא עוד לא נרשמה → הבקשה נשמרת, ותזכורת חוזרת תופיע בהמשך.
    """
    phone = _partner_phone(session)
    vacation_id = session.get("VacationID")
    user_id = session.get("UserID")
    if not phone or not vacation_id or not user_id:
        return []

    # בקשה חוזרת לאותו מספר — לא כותבים שוב את אותו הסבר.
    if session.get("_partner_recorded") == phone:
        return []
    session["_partner_recorded"] = phone

    result = partner_pairing.record_request(
        db, user_id=user_id, vacation_id=vacation_id, partner_phone=phone
    )
    kind = result.get("kind")
    name = result.get("partner_name")
    messages: list[dict] = []

    if kind == "matched":
        messages.append(
            _assistant(
                f"מצוין! גם {name or 'החברה שביקשת'} ביקשה אותך — "
                "השותפות נרשמה, ונעשה כל מאמץ לשבץ אתכן באותו חדר."
            )
        )
    elif kind == "partner_not_requested":
        messages.append(
            _assistant(
                f"{name} רשומה לנופש, אבל עדיין לא ביקשה אותך כשותפה. "
                "אפשר לשלוח לה בקשה — היא תופיע לה ברישום שלה, והשותפות תושלם כשהיא תבקש אותך.",
                ask="PARTNER_INVITE",
            )
        )
        session["_partner_invite"] = {"name": name, "phone": phone}
    elif kind == "partner_not_registered":
        messages.append(
            _assistant(
                f"רשמתי את הבקשה להיות עם {name or phone} בחדר. "
                "החברה הזו עוד לא נרשמה לנופש — הבקשה שמורה אצלנו, "
                "ואזכיר לך בכל שיחה חוזרת עד שהיא תירשם ותבקש אותך גם."
            )
        )
    elif kind == "chain":
        messages.append(
            _assistant(
                f"שימו לב: {result.get('blocked_by')} כבר רשומה כשותפה של {name}. "
                "אפשר להיות רק עם שותפה אחת, ולכן לא רשמתי את השותפות הזו. "
                "אם צריך לשנות — פנו אלינו ונסדר."
            )
        )
    elif kind == "self":
        messages.append(_assistant("זה מספר הטלפון שלך 🙂 — כתבי את הטלפון של החברה שאיתה תרצי להיות."))
    return messages


def _reminders(db: Session, session: dict) -> list[dict]:
    return [
        _assistant(text)
        for text in partner_pairing.pending_messages(
            db, user_id=session["UserID"], vacation_id=session["VacationID"]
        )
    ]


def _money(value: float | None) -> str:
    if value is None:
        return "—"
    return f"₪{value:,.0f}".replace(",", ",")


def _partner_summary(db: Session, session: dict) -> str:
    """מצב השותפות לסקירה: מאושר, ממתין (עדיין לא ביקשה / עדיין לא נרשמה), או אין."""
    phone = _partner_phone(session)
    user_id = session.get("UserID")
    vacation_id = session.get("VacationID")
    if not phone or not user_id or not vacation_id:
        return "ללא בקשת שותפות"

    status = (
        db.query(PartnerRequestStatus)
        .filter(
            PartnerRequestStatus.UserID == user_id,
            PartnerRequestStatus.VacationID == vacation_id,
            PartnerRequestStatus.PartnerPhone == phone,
            PartnerRequestStatus.Status == "pending",
        )
        .first()
    )
    if status:
        partner = db.query(User).filter(User.UserID == status.PartnerUserID).first() if status.PartnerUserID else None
        if partner:
            return f"עם {partner.Name} ({phone}) — ממתין לכך שגם היא תבקש אותך"
        return f"עם {phone} — ממתין לכך שתירשם לנופש ותבקש אותך"

    partner = partner_pairing._find_user_by_phone(db, phone)
    match = (
        partner_pairing._has_partner_request(db, user_id, partner.UserID, vacation_id)
        if partner is not None
        else None
    )
    if match is not None:
        other_id = match.UserIDMember2 if match.UserIDMember1 == user_id else match.UserIDMember1
        other = db.query(User).filter(User.UserID == other_id).first()
        return f"עם {other.Name if other else phone} ({phone}) — מאושר, נעשה מאמץ לשבץ יחד"

    # בקשה שלא נשמרה (למשל שרשרת או מספר עצמי) — לא מציגים אותה כשותפות.
    return f"עם {phone} — לא נשמרה; אפשר לעדכן בשיחה"


def _preference_labels(priorities: dict) -> list[str]:
    """{'SEA_VIEW': 1} → ['נוף לים (דירוג 1)'] לפי סדר הדירוג."""
    by_slug = {
        str(key.value if hasattr(key, "value") else key).lower(): label
        for key, label in PREFERENCE_HEBREW.items()
    }
    labels = []
    for key, rank in sorted(priorities.items(), key=lambda item: item[1]):
        slug = str(key.value if hasattr(key, "value") else key)
        labels.append(f"{by_slug.get(slug.lower(), slug)} (דירוג {rank})")
    return labels


def _accessibility_label(value) -> str:
    if isinstance(value, bool):
        return "צריכה חדר מונגש" if value else "לא נדרש"
    return str(value)


def registration_summary(db: Session, session: dict) -> dict | None:
    """כל פרטי הרישום לפני האישור הסופי — חישוב אחד בצד השרת.

    מוחזר גם ללקוח (לתצוגת כרטיס מסודר) וגם כנוסח טקסט לצ'אט.
    """
    vacation_info, _ = _vacation_info(db, session.get("VacationID"))
    if not vacation_info:
        return None

    known = _known(session)
    hotel = vacation_info.get("hotel") or {}
    dates = " – ".join(
        part
        for part in (
            _israeli_date(vacation_info.get("start_date")),
            _israeli_date(vacation_info.get("end_date")),
        )
        if part
    )
    name = known.get("QUESTION_NAME") or ""
    if not name and session.get("Phone"):
        identity = _known_identity(db, session)
        name = (identity or {}).get("name") or ""

    rows = [
        {"label": "שם", "value": name or "—"},
        {"label": "טלפון", "value": session.get("Phone") or "—"},
        {"label": "מייל", "value": known.get("QUESTION_EMAIL") or "—"},
        {
            "label": "נופש",
            "value": " · ".join(part for part in (hotel.get("name"), dates) if part) or "—",
        },
    ]
    if hotel.get("address"):
        rows.append({"label": "כתובת המלון", "value": hotel["address"]})
    if hotel.get("kosher"):
        rows.append({"label": "כשרות", "value": "מטבח כשר"})

    registration_type = REGISTRATION_TYPES.get(_registration_type(session) or "")
    if registration_type:
        rows.append({"label": "סוג ההרשמה", "value": registration_type})

    accessibility = known.get("QUESTION_ACCESSIBILITY")
    if accessibility not in (None, ""):
        rows.append({"label": "נגישות", "value": _accessibility_label(accessibility)})

    priorities = known.get("QUESTION_PREFERENCE_PRIORITY")
    preferences = _preference_labels(priorities) if isinstance(priorities, dict) else []
    rows.append({"label": "העדפות", "value": ", ".join(preferences) if preferences else "ללא העדפות"})
    rows.append({"label": "שותפות", "value": _partner_summary(db, session)})

    price = vacation_info.get("price_per_person")
    rows.append({"label": "מחיר לאדם", "value": _money(price)})

    text = "רגע לפני האישור — אלה הפרטים שיירשמו:\n" + "\n".join(
        f"• {row['label']}: {row['value']}" for row in rows
    )
    text += "\nאם הכל מדויק, כתבי 'כן, מאשרת'. אם משהו צריך תיקון, כתבי מה לשנות ואעדכן."
    if price is not None:
        text += "\nהמחיר הוא לאדם, לפני תוספות העדפות."
    return {"rows": rows, "text": text}


def _should_skip(db: Session, question: dict | None, identity: dict | None, known: dict) -> bool:
    """שם ומייל שכבר ידועים לטלפון הזה לא נשאלים שוב."""
    if not question or not identity or question["id"] in known:
        return False
    if question["id"] == "QUESTION_NAME":
        return bool(identity.get("name"))
    if question["id"] == "QUESTION_EMAIL":
        return bool(identity.get("email"))
    return False


def _resume_known(db: Session, session: dict) -> None:
    """משלים שם ומייל שהמערכת כבר יודעת לפי הטלפון, ומדלג על שאלותיהם."""
    identity = _known_identity(db, session)
    if not identity:
        return
    known = _known(session)
    if identity.get("name") and "QUESTION_NAME" not in known:
        _forward(db, session, "QUESTION_NAME", identity["name"])
    if identity.get("email") and "QUESTION_EMAIL" not in known:
        _forward(db, session, "QUESTION_EMAIL", identity["email"])


def _chips(question: dict | None, vacation_info: dict) -> list[str]:
    """כפתורי התשובה הקצרה — להעדפות, לפי ההעדפות שבאמת קיימות במלון של הנופש."""
    if not question:
        return []
    if question["id"] == _PREFERENCE_QUESTION_ID:
        names = [item["name"] for item in vacation_info.get("preference_inventory") or []]
        return [f"{name} 1" for name in (names or DEFAULT_PREFERENCE_NAMES)]
    return INLINE_ANSWERS.get(question["id"], [])


def _result(
    session: dict,
    messages: list[dict],
    current: dict | None,
    *,
    completed: bool,
    vacation_info: dict | None = None,
) -> dict:
    return {
        "session": _public_session(session),
        "messages": messages,
        "current_question": current,
        "completed": completed,
        "answer_chips": [] if completed else _chips(current, vacation_info or {}),
        "welcome_back": session.get("_welcome_back"),
    }


def start_session(db: Session, *, vacation_id: int) -> dict:
    vacation = db.query(Vacation).filter(Vacation.VacationID == vacation_id).first()
    if not vacation:
        raise HTTPException(status_code=404, detail="הנופש לא נמצא")

    repository = BotSessionRepository(db)
    session = repository.create(phone="", vacation_id=vacation_id)
    first_question = next_question(None)
    session["Status"] = "IN_PROGRESS"
    session["CurrentQuestionID"] = first_question["id"] if first_question else None
    session["UpdatedAt"] = datetime.now(timezone.utc).replace(tzinfo=None)
    repository.save(session)

    vacation_info, _ = _vacation_info(db, vacation_id)
    hotel = vacation_info.get("hotel") or {}
    intro = "שלום וברוכות הבאות לבריזה!"
    if hotel.get("name"):
        intro += f" ההרשמה היא לנופש ב{hotel['name']}"
        if vacation_info.get("start_date") and vacation_info.get("end_date"):
            intro += (
                f" בין {_israeli_date(vacation_info['start_date'])} "
                f"ל-{_israeli_date(vacation_info['end_date'])}"
            )
        intro += "."
    intro += " אשאל כמה שאלות קצרות — אפשר לענות על הכול בהודעה אחת, וכמובן לשאול אותי כל דבר בדרך."

    messages = [_assistant(intro)]
    if first_question:
        messages.append(_assistant(first_question["text"], ask=first_question["id"]))
    return _result(session, messages, first_question, completed=False)


def send_message(
    db: Session,
    *,
    session_id: int | None,
    vacation_id: int | None,
    message: str,
) -> dict:
    message = (message or "").strip()[:2000]
    if not message:
        raise HTTPException(status_code=400, detail="צריך לכתוב הודעה")

    if session_id is None:
        if not vacation_id:
            raise HTTPException(status_code=400, detail="צריך לבחור נופש")
        # קישור ישיר לשליחה בלי פתיחת שיחה — פותחים שיחה וממשיכים בהודעה.
        session_id = start_session(db, vacation_id=vacation_id)["session"]["SessionID"]
    elif vacation_id:
        current_session = BotSessionRepository(db).get(session_id)
        if current_session and current_session.get("VacationID") in (None, vacation_id):
            current_session["VacationID"] = vacation_id
            BotSessionRepository(db).save(current_session)

    repository = BotSessionRepository(db)
    session = repository.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="השיחה לא נמצאה")

    if session.get("Status") == "COMPLETED":
        return _result(
            session,
            [_assistant("הרישום כבר הושלם. אפשר לפתוח רישום חדש מהעמוד הזה, או לבדוק את השיבוץ בעמוד 'השיבוץ שלי'.")],
            get_question("QUESTION_COMPLETE"),
            completed=True,
        )

    messages: list[dict] = []

    # תשובה להצעת "שליחת בקשה" לשותפה — לא שאלת הרשמה, ומטופל כאן.
    invite = session.get("_partner_invite")
    if invite and session.get("UserID"):
        decision = parse_yes_no(message)
        if decision is not None:
            session.pop("_partner_invite", None)
            repository.save(session)
            if decision:
                outcome = partner_pairing.send_reminder(
                    db,
                    user_id=session["UserID"],
                    vacation_id=session.get("VacationID"),
                    partner_phone=invite.get("phone") or "",
                )
                messages.append(_assistant(outcome.get("message") or "הבקשה נרשמה."))
            else:
                messages.append(
                    _assistant(
                        "לא שלחתי בקשה. הבקשה לשותפות נשארת שמורה אצלנו, "
                        "ורק תושלם אם החברה תבקש אותך בהרשמה שלה."
                    )
                )
            return _continue(db, repository, session_id, messages, user_message=None)

    current = get_question(session.get("CurrentQuestionID")) or get_question("QUESTION_WELCOME")

    # טלפון ראשון מזוהה גם כשהוא מופיע בתוך משפט ארוך.
    if current and current["id"] == "QUESTION_WELCOME":
        phone = parse_phone(message)
        if phone and _forward(db, session, "QUESTION_WELCOME", phone):
            # מספר הטלפון המנורמל הוא הזהות של השיחה — בלעדיו אי אפשר לזהות
            # את המשתמשת ברישום הבא (בחירת שיבוץ והכרת הרישום הקודם).
            session["Phone"] = phone
            user = UserRepository(db).get_by_phone(phone)
            if user:
                session["UserID"] = user.UserID
            session["UpdatedAt"] = datetime.now(timezone.utc).replace(tzinfo=None)
            repository.save(session)
            session = repository.get(session_id) or session

            # נופשת חוזרת: מזהים אותה, משלימים שם/מייל שכבר ידועים ומדלגים עליהם.
            past = _past_registrations(db, phone)
            identity = _known_identity(db, session)
            if past or (identity and (identity.get("name") or identity.get("email"))):
                vacation_info, _ = _vacation_info(db, session.get("VacationID"))
                latest_vacation = (
                    _vacation_info(db, past[0].get("VacationID"))[0] if past else {}
                )
                vacation_label = None
                if latest_vacation.get("start_date"):
                    vacation_label = _israeli_date(latest_vacation["start_date"])
                    if latest_vacation.get("hotel"):
                        vacation_label = f"{latest_vacation['hotel'].get('name')}, {vacation_label}"
                session["_welcome_back"] = True
                messages.append(
                    _returning_greeting(
                        user,
                        past,
                        current_vacation_id=session.get("VacationID"),
                        hotel=(vacation_info.get("hotel") or {}).get("name"),
                        vacation_label=vacation_label,
                    )
                )
                _resume_known(db, session)
                repository.save(session)

            session = repository.get(session_id) or session
            return _continue(db, repository, session_id, messages, user_message=None)

    # תזכורת חוזרת על בקשות שותפות שעוד לא הושלמו (פעם ביום לכל בקשה).
    if session.get("UserID") and session.get("VacationID"):
        messages.extend(_reminders(db, session))

    # מגיעים לשאלת השם/המייל רק אחרי שהטלפון ידוע — מה שכבר שמור לא נשאל שוב.
    if current and current["id"] in {"QUESTION_NAME", "QUESTION_EMAIL"} and session.get("Phone"):
        before = _known(session)
        _resume_known(db, session)
        session = repository.get(session_id) or session
        if _known(session) != before:
            return _continue(db, repository, session_id, messages, user_message=message)

    direct = _direct_field(current, message)
    if direct == _PREFERENCE_QUESTION_ID:
        # "אין העדפות" בזמן שאלת השותפות — שולחים "לא" להעדפות ונשארים על אותה שאלה.
        result = _apply(
            db,
            repository,
            session_id,
            {_PREFERENCE_QUESTION_ID: "לא"},
            extracted={},
            user_message=None,
        )
        _restore_question(repository, session_id, current["id"])
        return result
    if direct:
        return _finish(
            db,
            repository,
            session_id,
            _apply(db, repository, session_id, {current["id"]: direct}, extracted={}, user_message=None),
            answered=current["id"],
        )

    # שאלה על הנופש — נענית מיד, והשאלה הנוכחית נשארת פתוחה.
    if message and _looks_like_hotel_question(message):
        context = _context(db, session)
        answer = llm_service.reply(message, context).text
        if answer:
            messages.append(_assistant(answer))
        if current:
            # שאלה על נופש אחר ("ושל חפץ חיים?") — הרישום כאן הוא לנופש הנוכחי, ומבהירים זאת.
            if _other_vacation(message.lower(), context.get("vacation") or {}):
                messages.append(
                    _assistant("הרישום כאן הוא לנופש שנבחר; לנופש אחר מתחילים הרשמה מהעמוד שלו.")
                )
            messages.append(_assistant(current["text"], ask=current["id"]))
        return _result(
            session,
            messages,
            current,
            completed=False,
            vacation_info=_vacation_info(db, session.get("VacationID"))[0],
        )

    # הודעה חופשית — חילוץ מובנה (סכמה). חסום כך ששדות שזוהו נשלחים
    # לשאלות לפי הסדר, לעולם לא לשאלה שכבר נענתה.
    vacation_info, preference_names = _vacation_info(db, session.get("VacationID"))

    if not llm_service.live:
        # בלי מודל: פירוש מקומי של כמה פרטים בהודעה אחת, לפני תשובת גיבוי.
        local = _local_fields(message, _known(session), preference_names)
        if local:
            return _finish(
                db,
                repository,
                session_id,
                _apply(db, repository, session_id, local, extracted={}, user_message=None),
                answered=current["id"] if current and current["id"] in local else None,
            )

    extracted = extract_fields(
        message,
        current_question=current,
        known=_known(session),
        preference_names=preference_names,
        vacation_info=vacation_info,
    )
    return _finish(
        db,
        repository,
        session_id,
        _apply(db, repository, session_id, extracted["fields"], extracted=extracted, user_message=message),
        answered=current["id"] if current and current["id"] in extracted["fields"] else None,
    )


def _skip_info(db: Session, repository: BotSessionRepository, session_id: int) -> BotSessionRepository:
    """מדלג על שאלות מידע (כמו סקירת ההעדפות) בלי שהן יוצגו כשאלה להמשך."""
    session = repository.get(session_id)
    for _ in range(5):
        if not session or session.get("Status") == "COMPLETED":
            break
        question = get_question(session.get("CurrentQuestionID"))
        if not question or question["id"] != "QUESTION_PREFERENCES_OVERVIEW":
            break
        if not _skip_question(db, session, repository):
            break
        session = repository.get(session_id)
    return repository


def _restore_question(repository: BotSessionRepository, session_id: int, question_id: str) -> None:
    """מחזיר את השיחה לשאלה שהייתה מוצגת — אחרי שדה שמולא מרשות."""
    session = repository.get(session_id)
    if not session or session.get("Status") == "COMPLETED":
        return
    session["CurrentQuestionID"] = question_id
    repository.save(session)


def _finish(
    db: Session,
    repository: BotSessionRepository,
    session_id: int,
    result: dict,
    *,
    answered: str | None = None,
) -> dict:
    """סוגר את התור אם התשובה הזו השלימה את ההרשמה.

    חלק מהמעברים (למשל האישור הסופי) מסומנים בזרימה כ"הושלם" ומדלגים על
    _apply, ולכן הרישום במסד נכתב כאן ולא רק מתוך _apply.
    """
    session = repository.get(session_id) or {}
    if session.get("_completed") and not result.get("completed"):
        session.pop("_completed", None)
        return _complete(db, repository, session_id, result.get("messages") or [], answered=answered)
    return result


def _continue(
    db: Session,
    repository: BotSessionRepository,
    session_id: int,
    messages: list[dict],
    *,
    user_message: str | None,
) -> dict:
    """מציג את השאלה הבאה (אחרי דילוגים) — בלי להגיד "לא הבנתי" על הודעה שנקראה."""
    session = _skip_info(db, repository, session_id)
    session = repository.get(session_id) or session
    if session.get("Status") == "COMPLETED":
        return _complete(db, repository, session_id, messages)

    current = get_question(session.get("CurrentQuestionID"))
    if user_message and current:
        answer = llm_service.reply(user_message, _context(db, session)).text
        if answer:
            messages.append(_assistant(answer))
    if current:
        text = current["text"]
        if current["id"] == "QUESTION_REGISTRATION_TYPE" and not messages:
            # הודעה ראשונה (מספר טלפון) — מזכירים שאפשר לענות על הכול ביחד.
            text = "מצוין, רשמתי את מספר הטלפון. " + text + " אפשר לענות על כמה שאלות בהודעה אחת."
        messages.append(_assistant(text, ask=current["id"]))
    return _result(
        session, messages, current, completed=False, vacation_info=_vacation_info(db, session.get("VacationID"))[0]
    )


def _complete(
    db: Session,
    repository: BotSessionRepository,
    session_id: int,
    messages: list[dict],
    *,
    answered: str | None = None,
) -> dict:
    """סיום ההרשמה: רשומת הנרשמת נשמרת במסד, ומכאן אפשר לזהות אותה לפי הטלפון."""
    session = repository.get(session_id) or {}
    if answered is None:
        answered = session.get("CurrentQuestionID")
    confirmation = _known(session).get("QUESTION_FINAL_CONFIRMATION")
    if answered == "QUESTION_FINAL_CONFIRMATION" and confirmation is not True:
        # אומרים "לא" לאישור הסופי — לא נרשמים, ומשאירים את השאלה פתוחה לאישור.
        session["Status"] = "IN_PROGRESS"
        session["CurrentQuestionID"] = "QUESTION_FINAL_CONFIRMATION"
        session.pop("_completed", None)
        repository.save(session)
        messages.append(
            _assistant("לא רשמתי אותך עדיין. אם תרצי להשלים את ההרשמה, כתבי 'כן' ואעדכן את הרישום.")
        )
        result = _result(session, messages, get_question("QUESTION_FINAL_CONFIRMATION"), completed=False)
        summary = registration_summary(db, session)
        if summary:
            result["summary"] = summary
        return result
    try:
        _register_in_db(db, session)
        if session.get("CurrentQuestionID") == "QUESTION_FINAL_CONFIRMATION":
            # האישור לא ניתן — הרישום נשמר במסד, אבל השיחה עדיין פתוחה.
            return _result(
                session,
                messages
                + [_assistant("הפרטים שמרתי במערכת. כדי להשתתף צריך אישור סופי — כתבי 'כן' ואשלים את הרישום.")],
                get_question("QUESTION_FINAL_CONFIRMATION"),
                completed=False,
            )
    except HTTPException as error:
        # למשל מייל שכבר שייך לנופשת אחרת — המספר נשאר, ומבקשים מייל אחר.
        session["CurrentQuestionID"] = "QUESTION_EMAIL"
        session["Status"] = "IN_PROGRESS"
        session.pop("_completed", None)
        repository.save(session)
        messages.append(_assistant(error.detail))
        return _continue(db, repository, session_id, messages, user_message=None)

    repository.save(session)
    session = repository.get(session_id) or session
    if session.get("UserID"):
        # הרישום נשמר במסד עכשיו — זה הרגע לזכור את בקשת השותפות (אם עוד לא נרשמה).
        messages.extend(_record_partner(db, session))
        repository.save(session)
        session = repository.get(session_id) or session
    summary = registration_summary(db, session)
    if summary:
        # סיכום מלא של מה שנשמר — לקריאה חוזרת לפני התשלום.
        messages.append(_assistant(summary["text"]))
    messages.append(
        _assistant(
            "הרישום הושלם. השיבוץ לחדרים יתפרסם בהמשך, ואפשר לבדוק אותו בעמוד 'השיבוץ שלי' לפי מספר הטלפון."
        )
    )
    result = _result(session, messages, get_question("QUESTION_COMPLETE"), completed=True)
    if summary:
        result["summary"] = summary
    if session.get("UserID") and session.get("VacationID"):
        result["partner_pending"] = partner_pairing.pending_for_user(
            db, user_id=session["UserID"], vacation_id=session["VacationID"]
        )
    return result


def _skip_question(db: Session, session: dict, repository: BotSessionRepository) -> bool:
    """דילוג על שאלת מידע או על שאלת קבוצה שאינה רלוונטית לסוג ההרשמה."""
    question = get_question(session.get("CurrentQuestionID"))
    if not question:
        return False
    if question["id"] == "QUESTION_PREFERENCES_OVERVIEW":
        flow = handle_answer(question["id"], "", _registration_type(session))
    elif not _is_allowed(question, _registration_type(session)):
        flow = handle_answer(question["id"], "", _registration_type(session))
    else:
        return False
    nxt = flow.get("next_question")
    next_id = nxt["id"] if isinstance(nxt, dict) else (nxt or "QUESTION_COMPLETE")
    session["CurrentQuestionID"] = next_id
    if next_id == "QUESTION_COMPLETE":
        session["Status"] = "COMPLETED"
    session["UpdatedAt"] = datetime.now(timezone.utc).replace(tzinfo=None)
    repository.save(session)
    return True


def _apply(
    db: Session,
    repository: BotSessionRepository,
    session_id: int,
    fields: dict[str, str],
    *,
    extracted: dict,
    user_message: str | None,
) -> dict:
    """מחיל שדות שזוהו על הזרימה, ומרכיב את ההודעות לתצוגה."""
    messages: list[dict] = []
    filled = 0
    seen = _answered_ids(repository.get(session_id) or {})
    session = repository.get(session_id)
    # תשובה לשאלה שמוצגת עכשיו תקפה גם אם נענתה בעבר (למשל אישור סופי
    # אחרי "לא") — אחרת הזרימה הייתה נתקעת על אותה שאלה.
    if session and fields.get(session.get("CurrentQuestionID")):
        seen.discard(session.get("CurrentQuestionID"))
    identity: dict | None = None

    for _ in range(10):
        session = repository.get(session_id) or session
        if not session or session.get("Status") == "COMPLETED":
            break
        if _skip_question(db, session, repository):
            continue
        question = get_question(session.get("CurrentQuestionID"))
        if not question or question["id"] in seen:
            break
        if question["id"] in {"QUESTION_NAME", "QUESTION_EMAIL"} and session.get("Phone"):
            if identity is None:
                identity = _known_identity(db, session)
                repository.save(session)
            if user_message is not None and _should_skip(db, question, identity, _known(session)):
                # השם/המייל שמורים אצלנו — ממלאים אותם בלי לשאול.
                if _forward(db, session, question["id"], identity[QUESTION_FACTS[question["id"]]]):
                    seen.add(question["id"])
                    continue
        value = fields.get(question["id"])
        if not value:
            if _skip_question(db, session, repository):
                continue
            break
        if not _forward(db, session, question["id"], str(value)):
            session = repository.get(session_id) or session
            if _skip_question(db, session, repository):
                continue
            break
        seen.add(question["id"])
        filled += 1

    session = repository.get(session_id) or session

    # הודעה על מצב השותפות — רק כשהתשובה הזו ענתה את שאלת השותפות, ולא
    # בכל שמירה של השדה (למשל השלמה חוזרת של הרישום).
    if "QUESTION_PARTNER_REQUEST" in fields and session.get("UserID"):
        note = _record_partner(db, session)
        repository.save(session)
        session = repository.get(session_id) or session
        messages.extend(note)

    current = get_question(session.get("CurrentQuestionID"))
    if fields and not _partner_only(fields):
        reply = extracted.get("reply")
        if reply:
            messages.append(_assistant(reply))
        elif user_message and _looks_like_hotel_question(user_message):
            # שאלה על הנופש ("איפה המלון וכמה עולה?") גם כשהיא מעורבת בפרטים —
            # תמיד נענית, ולא נבלעת בשאלת הטופס הבאה.
            answer = llm_service.reply(user_message, _context(db, session)).text
            if answer:
                messages.append(_assistant(answer))
    summary = None
    if current:
        if current["id"] == "QUESTION_FINAL_CONFIRMATION":
            # האישור הסופי מוצג רק אחרי כל הפרטים — לא "אישור בעיניים עצומות".
            summary = registration_summary(db, session)
            if summary:
                messages.append(_assistant(summary["text"]))
        messages.append(_assistant(current["text"], ask=current["id"]))
    if fields:
        result = _result(
            session, messages, current, completed=False, vacation_info=_vacation_info(db, session.get("VacationID"))[0]
        )
        if summary:
            result["summary"] = summary
        return result

    # לא זוהה שדה — שאלה נלווית או הודעה שלא הצלחנו לפרש.
    if user_message:
        # שאלה על הנופש נענית תמיד (גם בלי מודל); הודעה לא מובנת מקבלת רמז קצר.
        answer = (extracted.get("reply") or "").strip() if extracted.get("live") else ""
        must_answer = _looks_like_hotel_question(user_message)
        if not answer and (must_answer or looks_like_free_text_answer(user_message)):
            answer = (llm_service.reply(user_message, _context(db, session)).text or "").strip()
        if answer:
            messages.append(_assistant(answer))
        elif not must_answer:
            messages.append(_assistant(_not_understood(current)))
    if current:
        messages.append(_assistant(current["text"], ask=current["id"]))
    return _result(
        session, messages, current, completed=False, vacation_info=_vacation_info(db, session.get("VacationID"))[0]
    )
