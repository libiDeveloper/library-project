import re
from typing import Optional

YES_VALUES = {"כן", "כן!", "כן.", "yes", "y", "true", "ט"}
NO_VALUES = {"לא", "לא!", "לא.", "no", "n", "false", "פ"}

PREFERENCE_NAME_MAP = {
    "נוף לים": "SEA_VIEW",
    "sea view": "SEA_VIEW",
    "sea-view": "SEA_VIEW",
    "קומה נמוכה": "LOW_FLOOR",
    "קומה נמוך": "LOW_FLOOR",
    "קומת קרקע": "LOW_FLOOR",
    "קומה גבוהה": "HIGH_FLOOR",
    "קומה גבוה": "HIGH_FLOOR",
    "קומה עליונה": "HIGH_FLOOR",
    "קומה תחתונה": "LOW_FLOOR",
    "חדר מונגש": "ACCESSIBLE_ROOM",
    "נגישות": "ACCESSIBLE_ROOM",
    "חדר נגיש": "ACCESSIBLE_ROOM",
}

PREFERENCE_PATTERN = re.compile(
    # שם ההעדפה, ולפניו מילת יחס אופציונלית ("ל", "ב", "שה") — "נוף לים 1", "לנוף לים 1".
    r"(?:ל|ב|שה)?(?P<name>נוף לים|sea view|sea-view|קומה נמוכה|קומה נמוך|קומת קרקע|קומה גבוהה|קומה גבוה|קומה עליונה|קומה תחתונה|חדר מונגש|חדר נגיש|נגישות)\s*[:\-]?\s*"
    r"(?:דירוג\s*)?(?P<rating>\d+)",
    re.IGNORECASE,
)
# מספר דירוג תקין — למשל "נוף לים 7" הוא טעות, לא דירוג.
MAX_PREFERENCE_RATING = 5

PHONE_PATTERN = re.compile(r"(?:\+?972|0)?[0-9\-\s]{8,15}")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D+", "", value or "")
    if digits.startswith("972") and len(digits) >= 12:
        digits = "0" + digits[3:]
    return digits


def parse_yes_no(answer_text: str) -> Optional[bool]:
    if not answer_text:
        return None

    normalized = answer_text.strip().lower()
    if normalized in YES_VALUES:
        return True
    if normalized in NO_VALUES:
        return False

    for token in YES_VALUES:
        if token in normalized:
            return True
    for token in NO_VALUES:
        if token in normalized:
            return False

    return None


def parse_accessibility(answer_text: str) -> Optional[bool]:
    return parse_yes_no(answer_text)


def parse_phone(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None

    match = PHONE_PATTERN.search(answer_text)
    if not match:
        return None

    phone = normalize_phone(match.group(0))
    if len(phone) < 9:
        return None
    return phone


def parse_group_name(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None
    value = answer_text.strip()
    if len(value) < 2:
        return None
    return value[:255]


def parse_participants_count(answer_text: str) -> Optional[int]:
    if not answer_text:
        return None
    match = re.search(r"\d+", answer_text)
    if not match:
        return None
    count = int(match.group(0))
    if count <= 0:
        return None
    return count


def parse_email(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None

    email = answer_text.strip()
    if EMAIL_PATTERN.match(email):
        return email
    return None


def parse_name(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None
    cleaned = answer_text.strip()
    if len(cleaned) < 2:
        return None
    return cleaned[:255]


def parse_partner_request(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None

    cleaned = answer_text.strip()
    normalized = cleaned.lower()
    if normalized in {"לא", "אין", "none", "no"}:
        return None

    phone = parse_phone(cleaned)
    if phone:
        return phone

    if any(ch.isdigit() for ch in cleaned):
        return normalize_phone(cleaned)

    return None


def parse_preferences_priorities(answer_text: str) -> dict[str, int]:
    if not answer_text:
        return {}

    priorities: dict[str, int] = {}
    used_ratings: set[int] = set()

    for match in PREFERENCE_PATTERN.finditer(answer_text):
        name = match.group("name").strip().lower()
        rating = int(match.group("rating"))
        normalized = PREFERENCE_NAME_MAP.get(name, PREFERENCE_NAME_MAP.get(name.lower()))
        if (
            normalized
            and 0 < rating <= MAX_PREFERENCE_RATING
            and rating not in used_ratings
        ):
            priorities[normalized] = rating
            used_ratings.add(rating)

    return priorities


def detect_group_intent(answer_text: str) -> Optional[str]:
    if not answer_text:
        return None

    normalized = answer_text.strip().lower()
    if any(phrase in normalized for phrase in ["אני מנהלת קבוצה", "רישום קבוצה", "קבוצה חדשה", "אני רוצה לרשום קבוצה"]):
        return "group_manager"
    if any(phrase in normalized for phrase in ["מנהלת קבוצה", "מנהל קבוצה"]):
        return "group_manager"
    if any(phrase in normalized for phrase in ["אני חלק מקבוצה", "אני בקבוצה", "משתתפת בקבוצה", "חלק מקבוצה"]):
        return "group_member"
    if any(phrase in normalized for phrase in ["אני נרשמת לבד", "יחיד", "יחידנית", "פרטית"]):
        return "individual"
    return None