"""שיחות הבוט נשמרות במסד — שיחה ממשיכה גם אחרי איפוס הזיכרון של התהליך."""

from fastapi.testclient import TestClient

import controllers.BotController as bot_controller
from bot import llm as llm_module
from main import app

client = TestClient(app)


def _default_classification(message=None, current_question=None, *args, **kwargs):
    """בלי LLM: הסיווג הוא של הגיבוי המקומי, כמו בתנאי אמת בלי מפתח API."""
    if message is None:
        message = kwargs.get('message', '')
    if current_question is None:
        current_question = kwargs.get('current_question')
    return llm_module._fallback_classification(message, current_question)


def _new_session():
    response = client.post('/api/bot/sessions', json={'Phone': '0501234567'})
    assert response.status_code == 200
    session_id = response.json()['SessionID']
    assert client.post(f'/api/bot/sessions/{session_id}/verify-phone').status_code == 200
    first = client.post(
        f'/api/bot/sessions/{session_id}/answers',
        json={'QuestionID': 'QUESTION_INTRO', 'AnswerText': '0501234567', 'IsFinal': False},
    )
    assert first.status_code == 200
    # אחרי הטלפון מגיעה שאלת סוג הרישום; עונים עליה כדי להתקדם לשאלת השם.
    registration = _answer(session_id, 'יחידנית')
    assert registration.status_code == 200
    return session_id


def _answer(session_id, text):
    data = client.get(f'/api/bot/sessions/{session_id}/current-question').json()
    question = data.get('current_question') or {}
    return client.post(
        f'/api/bot/sessions/{session_id}/answers',
        json={'QuestionID': question.get('id'), 'AnswerText': text, 'IsFinal': False},
    )


def test_session_survives_in_memory_reset(monkeypatch):
    monkeypatch.setattr(bot_controller, 'classify_user_message', _default_classification)
    session_id = _new_session()
    assert _answer(session_id, 'רחל כהן').status_code == 200

    # מדמים הפעלה מחדש: מנקים כל מצב זיכרון אפשרי ב-Controller.
    for attr in ('SESSIONS', 'NEXT_SESSION_ID', 'NEXT_ANSWER_ID'):
        if hasattr(bot_controller, attr):
            setattr(bot_controller, attr, {} if attr == 'SESSIONS' else 1)

    data = client.get(f'/api/bot/sessions/{session_id}/current-question')
    assert data.status_code == 200
    assert data.json()['current_question']['id'] == 'QUESTION_EMAIL'

    saved = client.get(f'/api/bot/sessions/{session_id}')
    assert saved.status_code == 200
    answers = saved.json()['answers']
    assert [answer['QuestionID'] for answer in answers] == ['QUESTION_WELCOME', 'QUESTION_REGISTRATION_TYPE', 'QUESTION_NAME']
    assert [answer['AnswerID'] for answer in answers] == sorted(
        answer['AnswerID'] for answer in answers
    )


def test_session_answers_advance_after_db_reload(monkeypatch):
    monkeypatch.setattr(bot_controller, 'classify_user_message', _default_classification)
    session_id = _new_session()
    assert _answer(session_id, 'רחל כהן').status_code == 200
    assert _answer(session_id, 'rachel@example.com').status_code == 200
    assert _answer(session_id, 'לא').status_code == 200

    saved = client.get(f'/api/bot/sessions/{session_id}').json()
    question_ids = [answer['QuestionID'] for answer in saved['answers']]
    assert question_ids == [
        'QUESTION_WELCOME',
        'QUESTION_REGISTRATION_TYPE',
        'QUESTION_NAME',
        'QUESTION_EMAIL',
        'QUESTION_ACCESSIBILITY',
    ]
    assert saved['Status'] == 'IN_PROGRESS'
