from bot.parser import (
    detect_group_intent,
    parse_accessibility,
    parse_email,
    parse_group_name,
    parse_name,
    parse_partner_request,
    parse_participants_count,
    parse_phone,
    parse_preferences_priorities,
    parse_yes_no,
)


QUESTIONS = [
    {
        "id": "QUESTION_WELCOME",
        "text": "שלום וברוכות הבאות לבריזה! אני כאן ללוות אתכן לאורך ההרשמה. כדי להתחיל — כתבי לי את מספר הטלפון שלך.",
        "type": "phone",
        "required": True,
    },
    {
        "id": "QUESTION_REGISTRATION_TYPE",
        "text": "האם את נרשמת כיחידנית, כחלק מקבוצה, או כמנהלת קבוצה חדשה?",
        "type": "registration_type",
        "required": True,
    },
    {
        "id": "QUESTION_NAME",
        "text": "מה השם המלא שלך?",
        "type": "name",
        "required": True,
    },
    {
        "id": "QUESTION_EMAIL",
        "text": "מה כתובת המייל שלך? אם תרצי תוכניה, נוכל לשלוח גם לשם.",
        "type": "email",
        "required": True,
    },
    {
        "id": "QUESTION_ACCESSIBILITY",
        "text": "האם את זקוקה לחדר מונגש? זו שאלה חובה כדי שנוכל להתאים את הרישום נכון. כתבי כן או לא.",
        "type": "accessibility",
        "required": True,
    },
    {
        "id": "QUESTION_GROUP_NAME",
        "text": "מה שם הקבוצה שתרצי לרשום?",
        "type": "group_name",
        "required": False,
        "only_for": "group_manager",
    },
    {
        "id": "QUESTION_GROUP_SIZE",
        "text": "כמה משתתפות יש בקבוצה?",
        "type": "group_size",
        "required": False,
        "only_for": "group_manager",
    },
    {
        "id": "QUESTION_GROUP_PAYMENT",
        "text": "האם התשלום ייעשה כמקשה אחת עבור כל הקבוצה? כתבי כן אם מנהלת הקבוצה משלמת על כולן, או לא אם כל אחת משלמת לעצמה.",
        "type": "group_payment",
        "required": False,
        "only_for": "group_manager",
    },
    {
        "id": "QUESTION_PREFERENCES_OVERVIEW",
        "text": "כעת אסביר על ההעדפות. אפשר לדרג העדפות כמו נוף לים, קומה נמוכה, קומה גבוהה וחדר מונגש. דירוג 1 הוא הכי חשוב, 2 פחות, וכן הלאה. אי אפשר לתת אותו דירוג לשתי העדפות.",
        "type": "info",
        "required": False,
    },
    {
        "id": "QUESTION_PREFERENCE_PRIORITY",
        "text": "כתבי את ההעדפות שלך עם דירוגים, למשל: 'נוף לים 1, קומה נמוכה 2'. גם אם העדפה מסוימת מוגבלת או אזלה, עדיין אפשר לדרג אותה וננסה להתחשב.",
        "type": "preference_priority",
        "required": False,
    },
    {
        "id": "QUESTION_PARTNER_REQUEST",
        "text": "אם תרצי להיות עם חברה בחדר, כתבי את מספר הטלפון שלה בלבד. אם אין לך בקשה כזו, כתבי 'לא'. נעשה מאמץ לעזור אך ללא התחייבות, ומומלץ לוודא שההעדפות שלכן תואמות.",
        "type": "partner_request",
        "required": False,
    },
    {
        "id": "QUESTION_FINAL_CONFIRMATION",
        "text": "אחרי חישוב המחיר והצגת פרטי הרישום, האם תרצי לאשר סופית את ההשתתפות ולהמשיך לשלב התשלום? כתבי כן או לא.",
        "type": "final_confirmation",
        "required": True,
    },
    {
        "id": "QUESTION_COMPLETE",
        "text": "תודה רבה! ההרשמה נקלטה. השיבוץ לחדר יפורסם, ואפשר לבדוק אותו בכל רגע בעמוד «השיבוץ שלי» לפי מספר הטלפון.",
        "type": "done",
        "required": False,
    },
]

FINAL_CONFIRMATION_QUESTION = next(q for q in QUESTIONS if q["id"] == "QUESTION_FINAL_CONFIRMATION")


def get_question(question_id: str):
    if not question_id:
        return None
    if question_id == "QUESTION_INTRO":
        return {
            "id": "QUESTION_INTRO",
            "text": "שלום! אני כאן לעזור לך עם ההרשמה — נתחיל מהשלב הראשון.",
            "type": "intro",
            "required": True,
        }
    for question in QUESTIONS:
        if question["id"] == question_id:
            return question
    return None


def _is_question_allowed(question: dict, registration_type: str | None) -> bool:
    only_for = question.get("only_for")
    if only_for and only_for != registration_type:
        return False
    return True


def next_question(current_question_id: str = None, registration_type: str | None = None):
    if current_question_id is None:
        for question in QUESTIONS:
            if _is_question_allowed(question, registration_type):
                return question
        return None

    found_current = False
    for question in QUESTIONS:
        if not found_current:
            if question["id"] == current_question_id:
                found_current = True
            continue
        if _is_question_allowed(question, registration_type):
            return question
    return None


def handle_answer(question_id: str, answer_text: str, registration_type: str | None = None):
    if question_id == "QUESTION_WELCOME":
        # סוג ההרשמה נשאל בשאלה נפרדת (QUESTION_REGISTRATION_TYPE). אם כאן
        # נשמור גם את ה"יחידנית"/"קבוצה" שעלולה להופיע בהודעת הפתיחה,
        # ההשוואה בין השניים תצא לא עקבית והשאלה הבאה תישאר מאחור.
        return {
            "parsed": {"phone": parse_phone(answer_text)},
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_REGISTRATION_TYPE":
        return {
            "parsed": detect_group_intent(answer_text),
            "next_question": next_question(question_id, detect_group_intent(answer_text) or registration_type),
        }

    if question_id == "QUESTION_NAME":
        return {
            "parsed": parse_name(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_EMAIL":
        return {
            "parsed": parse_email(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_ACCESSIBILITY":
        return {
            "parsed": parse_accessibility(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_GROUP_NAME":
        return {
            "parsed": parse_group_name(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_GROUP_SIZE":
        return {
            "parsed": parse_participants_count(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_GROUP_PAYMENT":
        return {
            "parsed": parse_yes_no(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_PREFERENCES_OVERVIEW":
        return {
            "parsed": None,
            "next_question": next_question(question_id, registration_type),
        }
    if question_id == "QUESTION_PREFERENCE_PRIORITY":
        return {
            "parsed": parse_preferences_priorities(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_PARTNER_REQUEST":
        return {
            "parsed": parse_partner_request(answer_text),
            "next_question": next_question(question_id, registration_type),
        }

    if question_id == "QUESTION_FINAL_CONFIRMATION":
        confirmed = parse_yes_no(answer_text)
        # "לא" אינו סיום הרשמה — השאלה נשארת פתוחה עד לאישור מפורש.
        return {
            "parsed": confirmed,
            "next_question": next_question(question_id, registration_type) if confirmed else FINAL_CONFIRMATION_QUESTION,
        }

    return {
        "parsed": answer_text,
        "next_question": None,
    }