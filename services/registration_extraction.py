"""חילוץ פרטי הרישום משיחה חופשית בעזרת Claude.

האתר מציג שיחה וגם טופס. כל הודעה בטופס עוברת דרך זרימת השאלון הרגילה
(ולידציה, שמירה במסד, קידום השאלה). מה שמיוחד هنا הוא כאשר הנופשת
כותבת משפט חופשי שמכיל כמה פרטים בבת אחת ("שמי שרה כהן, המייל שלי
…, ונגישות לא נדרשת") — המודל מחזיר את הערכים לפי שדות, ואלה נשלחים
לזרימה כאילו הוקלדו בשאלות המתאימות.

החילוץ לא מחליף וולידציה: כל ערך מוחזר "כפי שנאמר", והזרימה בודקת אותו.
"""

from typing import Any

from bot.llm import llm_service
from bot.parser import parse_email, parse_name

FIELD_SCHEMA = {
    "type": "object",
    "properties": {
        "phone": {"type": ["string", "null"], "description": "מספר טלפון של הנרשמת, ספרות בלבד, או null"},
        "registration_type": {
            "type": ["string", "null"],
            "enum": ["יחידנית", "חלק מקבוצה", "מנהלת קבוצה", None],
        },
        "name": {"type": ["string", "null"]},
        "email": {"type": ["string", "null"]},
        "accessibility": {"type": ["boolean", "null"], "description": "true אם נדרש חדר מונגש"},
        "group_name": {"type": ["string", "null"]},
        "group_size": {"type": ["integer", "null"]},
        "group_pay_as_group": {"type": ["boolean", "null"]},
        "preferences": {
            "type": ["array", "null"],
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "rank": {"type": "integer", "minimum": 1},
                },
                "required": ["name", "rank"],
                "additionalProperties": False,
            },
        },
        "partner_phone": {
            "type": ["string", "null"],
            "description": "טלפון של חברה לחדר, או null אם אין בקשה",
        },
        "confirmation": {"type": ["boolean", "null"], "description": "אישור סופי, או null"},
        "question_text": {
            "type": ["string", "null"],
            "description": "אם ההודעה אינה תשובה אלא שאלה - נוסח השאלה, אחרת null",
        },
        "reply": {
            "type": ["string", "null"],
            "description": "תשובה קצרה, חמה ומדויקת לנופשת אם ההודעה כללה שאלה (1-3 משפטים), אחרת null",
        },
    },
    "required": [
        "phone",
        "registration_type",
        "name",
        "email",
        "accessibility",
        "group_name",
        "group_size",
        "group_pay_as_group",
        "preferences",
        "partner_phone",
        "confirmation",
        "question_text",
        "reply",
    ],
    "additionalProperties": False,
}

EXTRACTION_PROMPT = """אתה מחלץ נתונים משיחת הרשמה לנופש (בריזה).

קבל את הודעת הנופשת ומה שידוע עד כה, והחזר את *כל* הפרטים שמופיעים בהודעה לפי הסכמה.
כללים:
- רק מה שכתוב בהודעה. אין להשלים, לנחש או לשנות ערכים. ערך שלא הופיע — null.
- טלפון: ספרות בלבד, ללא רווחים ומקפים.
- סוג רישום: "יחידנית" / "חלק מקבוצה" / "מנהלת קבוצה" — רק אם ההודעה אומרת זאת.
- נגישות: true/ false רק אם ההודעה מתייחסת לחדר מונגש (למשל "לא צריך מונגש" → false).
- העדפות: שם העדפה כפי שמופיע ברשימת ההעדפות האפשרית, עם הדירוג (1 = הכי חשוב).
- אם ההודעה היא שאלה (על תאריכים, מחיר, מלון וכו') — question_text = נוסח השאלה, ושאר השדות null.
- אם ההודעה אינה מובנת — כל השדות null, ו-question_text null.
- אם ההודעה מכילה גם שאלה וגם פרטים — חלץ את הפרטים וגם ענה בקצרה ב-reply.
  ב-reply מותר להשתמש רק במידע שמופיע תחת "מה שכבר ידוע" ו"מידע על הנופש";
  אין להמציא מחירים, תאריכים או הנחות.
- "מידע על הנופש" מתאר את הנופש שנבחר: מלון, כתובת, כשרות, תוכנית, תאריכים, לילות,
  מחיר לאדם, חדרים וקומות, וכן תוספת המחיר לכל העדפה ב-preference_inventory.
  תשובה על מלון/תאריכים/מחיר/חדרים חייבת לכלול את הפרט המדויק משם, ולא ניסוח כללי.
ענה ב-JSON בלבד."""


def _normalize_phone(value: Any) -> str | None:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits if len(digits) >= 9 else None


def _preferences_to_text(items: list[dict[str, Any]] | None) -> str | None:
    if not items:
        return None
    ordered = sorted(
        (item for item in items if item.get("name")),
        key=lambda item: int(item.get("rank") or 99),
    )
    return ", ".join(f"{item['name']} {item['rank']}" for item in ordered) or None


def _clean(data: dict[str, Any] | None) -> dict[str, Any]:
    """ממפה את פלט המודל לשדות הזרימה (AnswerText) — רק ערכים שעברו בסיס."""
    data = data or {}
    cleaned: dict[str, Any] = {}

    phone = _normalize_phone(data.get("phone"))
    if phone:
        cleaned["QUESTION_WELCOME"] = phone

    registration_type = data.get("registration_type")
    if registration_type in {"יחידנית", "חלק מקבוצה", "מנהלת קבוצה"}:
        cleaned["QUESTION_REGISTRATION_TYPE"] = registration_type

    name = (data.get("name") or "").strip()
    if name and parse_name(name):
        cleaned["QUESTION_NAME"] = name

    email = (data.get("email") or "").strip()
    if email and parse_email(email):
        cleaned["QUESTION_EMAIL"] = email

    if isinstance(data.get("accessibility"), bool):
        # ניסוח שהפרסר של הזרימה מזהה בוודאות ("כן, צריך" / "לא, לא צריך").
        cleaned["QUESTION_ACCESSIBILITY"] = (
            "כן, צריך חדר מונגש" if data["accessibility"] else "לא, לא צריך"
        )

    group_name = (data.get("group_name") or "").strip()
    if group_name:
        cleaned["QUESTION_GROUP_NAME"] = group_name

    group_size = data.get("group_size")
    if isinstance(group_size, int) and group_size > 0:
        cleaned["QUESTION_GROUP_SIZE"] = str(group_size)

    if isinstance(data.get("group_pay_as_group"), bool):
        cleaned["QUESTION_GROUP_PAYMENT"] = "כן" if data["group_pay_as_group"] else "לא"

    preferences_text = _preferences_to_text(data.get("preferences"))
    if preferences_text:
        cleaned["QUESTION_PREFERENCE_PRIORITY"] = preferences_text

    # "לא" כאן פירושו "אין בקשה לשותפה" — ולכן לא נכשל בבדיקת השדה.
    partner_phone = _normalize_phone(data.get("partner_phone"))
    has_partner_request = partner_phone or "שותפה" in str(data.get("question_text") or "")
    if has_partner_request:
        cleaned["QUESTION_PARTNER_REQUEST"] = partner_phone or "לא"

    if isinstance(data.get("confirmation"), bool):
        cleaned["QUESTION_FINAL_CONFIRMATION"] = "כן" if data["confirmation"] else "לא"

    return cleaned


def extract_fields(
    message: str,
    current_question: dict[str, Any] | None = None,
    known: dict[str, Any] | None = None,
    preference_names: list[str] | None = None,
    vacation_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """מחזיר {"fields": {...}, "question": str|None, "live": bool}."""
    fallback = {key: None for key in FIELD_SCHEMA["required"]}
    result = llm_service.chat_json(
        system=EXTRACTION_PROMPT,
        payload={
            "הודעה": message,
            "השאלה הנוכחית": (current_question or {}).get("text"),
            "מה שכבר ידוע": known or {},
            "ההעדפות האפשריות": preference_names or [],
            "מידע על הנופש": vacation_info or {},
        },
        schema=FIELD_SCHEMA,
        fallback=fallback,
    )
    data = result.data or fallback
    question_text = (data.get("question_text") or "").strip() or None
    return {
        "fields": _clean(data),
        "question": question_text,
        "reply": (data.get("reply") or "").strip() or None,
        "live": result.live,
    }


def looks_like_free_text_answer(message: str) -> bool:
    """הודעה ארוכה או עתירת סימני פיסוק — סימן לכמה פרטים במשפט אחד."""
    text = (message or "").strip()
    return len(text) > 40 or text.count(",") >= 2


