from datetime import date, datetime
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from bot.bot import build_bot_context, answer_registration_message, classify_user_message
from bot.flow import get_question, handle_answer, next_question
from bot.llm import llm_service, _fallback_answer
from bot.parser import parse_accessibility, parse_yes_no
from bot.validation import is_valid_email
from database.dependencies import get_db
from dtos import BotAnswerCreateDTO, BotSessionCreateDTO, BotSessionDTO
from models import Group, User
from services.mapper.BotProcessor import bot_processor_service
from services.repository.group_members_repository import GroupMembersRepository
from services.repository.group_repository import GroupRepository
from services.repository.user_repository import UserRepository

router = APIRouter(prefix="/bot", tags=["Bot"])

SESSIONS: dict[int, dict] = {}
NEXT_SESSION_ID = 1
NEXT_ANSWER_ID = 1


def _get_vacation_context(db: Session, session) -> tuple[dict, dict]:
    vacation_context = {}
    hotel_context = {}

    if not session.VacationID:
        return vacation_context, hotel_context

    try:
        from models import Vacation

        vac = db.query(Vacation).filter(Vacation.VacationID == session.VacationID).first()
        if not vac:
            return vacation_context, hotel_context

        vacation_context = {
            "vacation_id": vac.VacationID,
            "start_date": vac.StartV.isoformat() if getattr(vac, "StartV", None) else None,
            "end_date": vac.EndV.isoformat() if getattr(vac, "EndV", None) else None,
            "basic_cost": float(vac.BasicCost) if getattr(vac, "BasicCost", None) is not None else None,
            "hotel_id": getattr(vac, "HotelID", None),
        }

        hotel = vac.hotel if getattr(vac, "hotel", None) else None
        if hotel:
            hotel_context = {
                "hotel_id": hotel.HotelID,
                "name": hotel.Name,
                "address": hotel.Address,
            }
    except Exception:
        return vacation_context, hotel_context

    return vacation_context, hotel_context


def _get_group_context(db: Session, session) -> Group | None:
    if session.GroupID:
        return GroupRepository(db).get_by_id(session.GroupID)

    if session.Phone:
        members = GroupMembersRepository(db).get_by_telephone(session.Phone)
        if members:
            return GroupRepository(db).get_by_id(members[0].GroupID)

    return None


def _collect_session_answers(session) -> dict[str, object]:
    answers = {}
    for answer in getattr(session, "answers", []) or []:
        try:
            if isinstance(answer, dict):
                answers[answer["QuestionID"]] = answer.get("ParsedValue")
            else:
                answers[answer.QuestionID] = answer.get_parsed_value()
        except Exception:
            if isinstance(answer, dict):
                answers[answer["QuestionID"]] = answer.get("AnswerText")
            else:
                answers[answer.QuestionID] = answer.AnswerText
    return answers


def _derive_registration_type(session, answers: dict[str, object], group: Group | None) -> str | None:
    intro = answers.get("QUESTION_WELCOME")
    if isinstance(intro, dict) and intro.get("registration_type"):
        return intro.get("registration_type")

    explicit = answers.get("QUESTION_REGISTRATION_TYPE")
    if isinstance(explicit, str):
        return explicit

    if session.GroupID or group:
        return "group_member"

    return "individual"


def _build_missing_required_fields(answers: dict[str, object], registration_type: str | None) -> list[str]:
    missing = []

    intro = answers.get("QUESTION_WELCOME")
    phone = intro.get("phone") if isinstance(intro, dict) else None
    if not phone:
        missing.append("phone")

    if not answers.get("QUESTION_REGISTRATION_TYPE") and registration_type not in {"group_member", "individual", "group_manager"}:
        missing.append("registration_type")
    if not answers.get("QUESTION_NAME"):
        missing.append("name")
    if not answers.get("QUESTION_EMAIL"):
        missing.append("email")
    if answers.get("QUESTION_ACCESSIBILITY") is None:
        missing.append("accessibility")

    if registration_type == "group_manager":
        if not answers.get("QUESTION_GROUP_NAME"):
            missing.append("group_name")
        if not answers.get("QUESTION_GROUP_SIZE"):
            missing.append("group_size")
        if answers.get("QUESTION_GROUP_PAYMENT") is None:
            missing.append("group_payment")

    return missing


def _build_db_answers(vacation_context: dict, hotel_context: dict) -> dict:
    return {
        "maternity": "יש החזרים, אך הדבר צריך להיות מתואם מול המלון או הקופה ולא דרכנו.",
        "babies": "אנחנו מעדיפים שלא, אבל יש אפשרות בתוספת תשלום, ואין אפשרות להכניס תינוקות לאולם. קיימת שמרטפיה.",
        "accessibility": "יש חדרים מונגשים לבחירתכן.",
        "program": "אפשר לשלוח תוכניה לכתובת מייל.",
        "dates": {
            "start_date": vacation_context.get("start_date"),
            "end_date": vacation_context.get("end_date"),
        },
        "location": {
            "hotel_name": hotel_context.get("name"),
            "hotel_address": hotel_context.get("address"),
        },
    }


def _get_preference_inventory(db: Session, session) -> list[dict]:
    inventory: list[dict] = []

    if not session.VacationID:
        return inventory

    try:
        from models import CustomerPreferences, HotelPreferences, Preferences, RoomPreferences, Vacation

        vacation = db.query(Vacation).filter(Vacation.VacationID == session.VacationID).first()
        if not vacation or not getattr(vacation, "HotelID", None):
            return inventory

        hotel_preferences = (
            db.query(HotelPreferences, Preferences)
            .join(Preferences, Preferences.PreferencesID == HotelPreferences.PreferenceID)
            .filter(HotelPreferences.HotelID == vacation.HotelID)
            .all()
        )

        for hotel_pref, preference in hotel_preferences:
            room_pref_count = (
                db.query(RoomPreferences)
                .filter(RoomPreferences.PreferenceID == preference.PreferencesID)
                .count()
            )
            selected_count = (
                db.query(CustomerPreferences)
                .filter(
                    CustomerPreferences.VacationID == session.VacationID,
                    CustomerPreferences.PreferencesID == preference.PreferencesID,
                )
                .count()
            )
            inventory.append(
                {
                    "preference_id": preference.PreferencesID,
                    "preference_type": str(preference.PreferenceType),
                    "price": float(hotel_pref.Price) if getattr(hotel_pref, "Price", None) is not None else None,
                    "capacity_estimate": room_pref_count,
                    "requested_count": selected_count,
                    "available": selected_count < room_pref_count if room_pref_count else False,
                }
            )
    except Exception:
        return inventory

    return inventory


def _build_partner_request_context(db: Session, session) -> dict:
    partner_phone = None
    for answer in getattr(session, "answers", []) or []:
        question_id = answer["QuestionID"] if isinstance(answer, dict) else answer.QuestionID
        if question_id == "QUESTION_PARTNER_REQUEST":
            try:
                partner_phone = answer.get("ParsedValue") if isinstance(answer, dict) else answer.get_parsed_value()
            except Exception:
                partner_phone = None

    if not partner_phone:
        return {}

    partner_user = UserRepository(db).get_by_phone(partner_phone)
    return {
        "requested_partner_phone": partner_phone,
        "partner_exists": bool(partner_user),
        "partner_user_id": partner_user.UserID if partner_user else None,
        "message": "נעשה מאמץ לשבץ אתכן יחד, אך ללא התחייבות. מומלץ לוודא שההעדפות שלכן תואמות.",
    }


@router.post("/sessions", response_model=BotSessionDTO)
def create_session(payload: BotSessionCreateDTO, db: Session = Depends(get_db)):
    global NEXT_SESSION_ID

    now = datetime.utcnow()
    session = {
        "SessionID": NEXT_SESSION_ID,
        "UserID": None,
        "VacationID": payload.VacationID,
        "GroupID": payload.GroupID,
        "Phone": payload.Phone,
        "Status": "PENDING",
        "CurrentQuestionID": None,
        "CreatedAt": now,
        "UpdatedAt": now,
        "answers": [],
    }
    SESSIONS[NEXT_SESSION_ID] = session
    NEXT_SESSION_ID += 1
    return session


@router.get("/sessions/{session_id}", response_model=BotSessionDTO)
def get_session(session_id: int, db: Session = Depends(get_db)):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Bot session not found")
    return session


@router.get("/sessions/{session_id}/current-question")
def get_current_question(session_id: int, db: Session = Depends(get_db)):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Bot session not found")

    if not session.get("CurrentQuestionID"):
        first_question = next_question(None)
        if first_question:
            session["CurrentQuestionID"] = first_question["id"]
            session["UpdatedAt"] = datetime.utcnow()

    return {
        "current_question": get_question(session.get("CurrentQuestionID")) if session.get("CurrentQuestionID") else None,
        "session": session,
    }


@router.post("/sessions/{session_id}/verify-phone")
def verify_phone(session_id: int, db: Session = Depends(get_db)):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Bot session not found")

    session_obj = SimpleNamespace(**session)
    user = UserRepository(db).get_by_phone(session_obj.Phone)
    group = _get_group_context(db, session_obj)

    session["Status"] = "IN_PROGRESS"
    session["UserID"] = user.UserID if user else None
    first_question = next_question(None)
    session["CurrentQuestionID"] = first_question["id"] if first_question else None
    session["UpdatedAt"] = datetime.utcnow()

    if user:
        group_text = f"את שייכת לקבוצה {group.GroupName}." if group else "נראה שאת נרשמת כיחידנית."
        payment_text = ""
        if group:
            payment_text = " התשלום לקבוצה מרוכז." if group.PaidAsAGroup else " כל משתתפת בקבוצה משלמת בנפרד."
        message = f"שלום {user.Name}, שמחתי להכיר. {group_text}{payment_text}"
    else:
        message = None

    return {
        "message": message,
        "group_name": group.GroupName if group else None,
        "has_group_discount": bool(group and group.PaidAsAGroup),
        "session": session,
        "next_question": get_question(session.get("CurrentQuestionID")),
    }


@router.post("/sessions/{session_id}/answers")
@router.post("/sessions/{session_id}/answers/")
async def add_answer(session_id: int, request: Request, db: Session = Depends(get_db)):
    global NEXT_ANSWER_ID

    try:
        llm_service.ensure_configured()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    payload_data = {}
    try:
        payload_data = await request.json()
    except Exception:
        try:
            payload_data = await request.form()
            payload_data = {k: v for k, v in payload_data.items()}
        except Exception:
            payload_data = {}

    if not isinstance(payload_data, dict):
        payload_data = {}

    if isinstance(payload_data, dict):
        payload = BotAnswerCreateDTO(
            QuestionID=payload_data.get("QuestionID") or payload_data.get("question_id") or payload_data.get("questionId"),
            AnswerText=payload_data.get("AnswerText") or payload_data.get("answer_text") or payload_data.get("message") or payload_data.get("text") or "",
            IsFinal=payload_data.get("IsFinal") if "IsFinal" in payload_data else payload_data.get("is_final", False),
        )
    else:
        payload = BotAnswerCreateDTO(QuestionID=None, AnswerText="", IsFinal=False)

    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Bot session not found")

    current_status = session.get("Status")
    if current_status in {None, "PENDING"}:
        session["Status"] = "IN_PROGRESS"
        session["UpdatedAt"] = datetime.utcnow()
    elif current_status != "IN_PROGRESS":
        raise HTTPException(status_code=400, detail="Session is not in progress")

    question_id = payload.QuestionID or session.get("CurrentQuestionID") or "QUESTION_INTRO"
    effective_question_id = question_id
    is_free_chat_turn = not payload.QuestionID and not session.get("CurrentQuestionID")
    if question_id == "QUESTION_INTRO":
        effective_question_id = "QUESTION_WELCOME"

    session_obj = SimpleNamespace(**session)
    group = _get_group_context(db, session_obj)
    answers_before = _collect_session_answers(session_obj)
    registration_type = _derive_registration_type(session_obj, answers_before, group)

    if is_free_chat_turn:
        parse_result = {"parsed": None, "next_question": None}
        parsed_value = None
    else:
        parse_result = handle_answer(effective_question_id, payload.AnswerText, registration_type)
        parsed_value = parse_result.get("parsed")

        if effective_question_id == "QUESTION_WELCOME":
            if not isinstance(parsed_value, dict) or not parsed_value.get("phone"):
                raise HTTPException(status_code=400, detail="כדי להתחיל צריך להזין מספר טלפון תקין.")
        if effective_question_id == "QUESTION_REGISTRATION_TYPE" and not parsed_value:
            raise HTTPException(status_code=400, detail="כתבי אם את יחידנית, חלק מקבוצה או מנהלת קבוצה.")
        if effective_question_id == "QUESTION_NAME" and not parsed_value:
            raise HTTPException(status_code=400, detail="לא הצלחתי לזהות שם מלא תקין.")
        if effective_question_id == "QUESTION_EMAIL":
            if not parsed_value or not is_valid_email(parsed_value):
                raise HTTPException(status_code=400, detail="כתובת המייל לא תקינה, נסי שוב.")
        if effective_question_id == "QUESTION_ACCESSIBILITY":
            acc = parse_accessibility(payload.AnswerText)
            if acc is None:
                raise HTTPException(status_code=400, detail="לא הצלחתי להבין את תשובת הנגישות. כתבי 'כן' או 'לא'.")
            parsed_value = acc
        if effective_question_id == "QUESTION_GROUP_NAME" and not parsed_value:
            raise HTTPException(status_code=400, detail="יש לציין שם קבוצה.")
        if effective_question_id == "QUESTION_GROUP_SIZE" and not parsed_value:
            raise HTTPException(status_code=400, detail="יש לציין מספר משתתפות תקין.")
        if effective_question_id == "QUESTION_GROUP_PAYMENT" and parsed_value is None:
            raise HTTPException(status_code=400, detail="יש לציין אם התשלום קבוצתי או אישי.")
        if effective_question_id == "QUESTION_PREFERENCE_PRIORITY" and not parsed_value:
            raise HTTPException(status_code=400, detail="לא הצלחתי לזהות את הדירוג. כתבי למשל 'נוף לים 1'.")
        if effective_question_id == "QUESTION_PARTNER_REQUEST":
            cleaned = payload.AnswerText.strip().lower()
            if cleaned and parsed_value is None and cleaned not in ("לא", "אין", "no", "none"):
                raise HTTPException(status_code=400, detail="אנא צייני מספר טלפון תקין של החברה, או כתבי 'לא' אם אין חברה.")
        if effective_question_id == "QUESTION_FINAL_CONFIRMATION":
            confirmation = parse_yes_no(payload.AnswerText)
            if confirmation is None:
                raise HTTPException(status_code=400, detail="כתבי כן או לא כדי לאשר סופית.")
            parsed_value = confirmation

        if parsed_value is not None:
            answers = session.get("answers") or []
            answers.append(
                {
                    "AnswerID": NEXT_ANSWER_ID,
                    "SessionID": session_id,
                    "QuestionID": effective_question_id,
                    "AnswerText": payload.AnswerText,
                    "ParsedValue": parsed_value,
                    "IsFinal": payload.IsFinal,
                    "CreatedAt": datetime.utcnow(),
                }
            )
            session["answers"] = answers
            session_obj = SimpleNamespace(**session)
            bot_processor_service.process_answer(db, session_obj, effective_question_id, parsed_value)
            NEXT_ANSWER_ID += 1

    saved_answer = session["answers"][-1] if session.get("answers") else None

    current_question = get_question(session.get("CurrentQuestionID") or effective_question_id)
    next_q = parse_result.get("next_question")

    session_obj = SimpleNamespace(**session)
    answers_after = _collect_session_answers(session_obj)
    if effective_question_id and not is_free_chat_turn:
        answers_after[effective_question_id] = saved_answer["ParsedValue"] if saved_answer else payload.AnswerText

    registration_type = _derive_registration_type(session_obj, answers_after, group)
    vacation_context, hotel_context = _get_vacation_context(db, session_obj)
    preference_inventory = _get_preference_inventory(db, session_obj)
    missing_required_fields = _build_missing_required_fields(answers_after, registration_type)
    final_confirmation_ready = len(missing_required_fields) == 0
    partner_request_context = _build_partner_request_context(db, session_obj)

    if effective_question_id == "QUESTION_FINAL_CONFIRMATION":
        if parsed_value is True and not final_confirmation_ready:
            raise HTTPException(
                status_code=400,
                detail=f"לא ניתן לאשר סופית עדיין. חסרים פרטים: {', '.join(missing_required_fields)}",
            )

    if isinstance(next_q, dict):
        next_question_context = next_q
        next_question_id = next_q["id"]
    else:
        next_question_id = next_q
        next_question_context = get_question(next_question_id) if next_question_id else None

    db_answers = _build_db_answers(vacation_context, hotel_context)
    llm_context = build_bot_context(
        session_id=session["SessionID"],
        phone=session["Phone"],
        group_name=group.GroupName if group else None,
        has_group_discount=bool(group and group.PaidAsAGroup),
        registration_type=registration_type,
        user_name=getattr(UserRepository(db).get_by_id(session["UserID"]), "Name", None) if session.get("UserID") else None,
        vacation=vacation_context,
        hotel=hotel_context,
        current_question=current_question,
        next_question=next_question_context,
        preference_inventory=preference_inventory,
        db_answers=db_answers,
        missing_required_fields=missing_required_fields,
        final_confirmation_ready=final_confirmation_ready,
        partner_request=partner_request_context,
    )

    try:
        inquiry = classify_user_message(payload.AnswerText, session.get("CurrentQuestionID"))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM classification failed: {str(exc)}")

    if inquiry != "registration" or is_free_chat_turn:
        try:
            message = answer_registration_message(payload.AnswerText, llm_context)
        except Exception:
            message = _fallback_answer(payload.AnswerText, llm_context)

        if not message or not str(message).strip():
            message = _fallback_answer(payload.AnswerText, llm_context)

        response_next_question_id = next_question_id or session.get("CurrentQuestionID") or "QUESTION_WELCOME"

        session["CurrentQuestionID"] = response_next_question_id or session.get("CurrentQuestionID")
        session["UpdatedAt"] = datetime.utcnow()

        response = {
            "inquiry": inquiry,
            "message": message,
            "next_question": get_question(response_next_question_id) if response_next_question_id else None,
            "session": {
                "SessionID": session["SessionID"],
                "UserID": session.get("UserID"),
                "VacationID": session.get("VacationID"),
                "GroupID": session.get("GroupID"),
                "Phone": session["Phone"],
                "Status": session.get("Status"),
                "CurrentQuestionID": session.get("CurrentQuestionID"),
            },
            "db_answers": db_answers,
            "missing_required_fields": missing_required_fields,
        }

        if inquiry == "dates":
            response["start_date"] = vacation_context.get("start_date")
            response["end_date"] = vacation_context.get("end_date")
        if inquiry == "location":
            response["hotel_name"] = hotel_context.get("name")
            response["hotel_address"] = hotel_context.get("address")

        return response

    if effective_question_id == "QUESTION_FINAL_CONFIRMATION" and parsed_value is True:
        session["Status"] = "COMPLETED"
        next_question_id = "QUESTION_COMPLETE"

    session["CurrentQuestionID"] = next_question_id or session.get("CurrentQuestionID")
    session["UpdatedAt"] = datetime.utcnow()

    response_message = None
    if effective_question_id in {"QUESTION_ACCESSIBILITY", "QUESTION_PARTNER_REQUEST", "QUESTION_PREFERENCE_PRIORITY", "QUESTION_FINAL_CONFIRMATION"}:
        try:
            response_message = answer_registration_message(payload.AnswerText, llm_context)
        except Exception:
            response_message = None

    if not response_message or not str(response_message).strip():
        response_message = _fallback_answer(payload.AnswerText, llm_context)

    return {
        "answer": saved_answer,
        "message": response_message,
        "next_question": get_question(session.get("CurrentQuestionID")) if session.get("CurrentQuestionID") else None,
        "session": {
            "SessionID": session["SessionID"],
            "UserID": session.get("UserID"),
            "VacationID": session.get("VacationID"),
            "GroupID": session.get("GroupID"),
            "Phone": session["Phone"],
            "Status": session.get("Status"),
            "CurrentQuestionID": session.get("CurrentQuestionID"),
        },
        "group_context": {
            "group_name": group.GroupName if group else None,
            "paid_as_group": bool(group and group.PaidAsAGroup),
        },
        "registration_type": registration_type,
        "preference_inventory": preference_inventory,
        "missing_required_fields": missing_required_fields,
        "final_confirmation_ready": final_confirmation_ready,
        "partner_request": partner_request_context,
        "server_date": date.today().isoformat(),
    }


@router.post("/sessions/{session_id}/complete")
def complete_session(session_id: int, db: Session = Depends(get_db)):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Bot session not found")

    session["Status"] = "COMPLETED"
    session["UpdatedAt"] = datetime.utcnow()
    return {"message": "Session completed", "session_id": session["SessionID"]}