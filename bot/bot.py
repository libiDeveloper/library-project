from typing import Any

from bot.llm import llm_service


def build_bot_context(
    *,
    session_id: int | None = None,
    phone: str | None = None,
    group_name: str | None = None,
    has_group_discount: bool | None = None,
    registration_type: str | None = None,
    user_name: str | None = None,
    current_question: dict[str, Any] | None = None,
    next_question: dict[str, Any] | None = None,
    vacation: dict[str, Any] | None = None,
    hotel: dict[str, Any] | None = None,
    preference_inventory: list[dict[str, Any]] | None = None,
    db_answers: dict[str, Any] | None = None,
    missing_required_fields: list[str] | None = None,
    final_confirmation_ready: bool | None = None,
    partner_request: dict[str, Any] | None = None,
    chosen_preferences: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "session_id": session_id,
        "phone": phone,
        "group_name": group_name,
        "has_group_discount": has_group_discount,
        "registration_type": registration_type,
        "user_name": user_name,
        "vacation": vacation or {},
        "hotel": hotel or {},
        "current_question": current_question or {},
        "next_question": next_question or {},
        "preference_inventory": preference_inventory or [],
        "db_answers": db_answers or {},
        "missing_required_fields": missing_required_fields or [],
        "final_confirmation_ready": final_confirmation_ready,
        "partner_request": partner_request or {},
        "chosen_preferences": chosen_preferences or [],
    }


def answer_registration_message(
    user_message: str,
    context: dict[str, Any] | None = None,
) -> str:
    return llm_service.answer(user_message=user_message, context=context or {})


def classify_user_message(
    user_message: str,
    current_question_id: str | None = None,
) -> str:
    return llm_service.classify_message(message=user_message, current_question=current_question_id)