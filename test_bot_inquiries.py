from fastapi.testclient import TestClient
from main import app
from bot.llm import llm_service
from controllers import BotController as bot_controller
from services.repository.user_repository import UserRepository
from services.repository.vacation_repository import VacationRepository

from bot import llm as llm_module

client = TestClient(app)


def _stub(monkeypatch, labels=('maternity', 'dates', 'location'), strict=False):
    """מדמה מודל שתמיד עונה 'unrelated' (כמו מודל אמיתי שמפספס לפעמים),
    והגיבוי המקומי (bot.llm._fallback_classification) הוא שמייצר את התווית
    האמיתית. כך נבדק גם ניתוב השאלות הנלוות וגם המקרה שבו הסיווג של המודל
    שגוי: תשובת שאלון תקינה ("רחל כהן") נשמרת בכל זאת, ושאלה אמיתית
    ("איך נבנה כוס תה?") נשארת כשאלה צדדית."""
    labels = tuple(labels)
    assert not strict, 'strict no longer needed: the stub always returns unrelated'

    def classify(message=None, current_question=None, *args, **kwargs):
        return 'unrelated'

    monkeypatch.setattr(llm_service, 'classify_message', classify)


def _answer(client, session_id, text):
    """שולח תשובה עם השאלה הנוכחית של השיחה (כמו הלקוח האמיתי)."""
    data = client.get(f'/api/bot/sessions/{session_id}/current-question').json()
    question = data.get('current_question') or {}
    return client.post(
        f'/api/bot/sessions/{session_id}/answers',
        json={'QuestionID': question.get('id'), 'AnswerText': text, 'IsFinal': False},
    )


def setup_test_session(db):
    # create a session for existing user (assumes user with phone 0501234567 exists)
    user_repo = UserRepository(db)
    user = user_repo.get_by_phone('0501234567')
    vac_repo = VacationRepository(db)
    vacations = vac_repo.get_all()
    vac_id = vacations[0].VacationID if vacations else None
    return {'Phone': '0501234567', 'VacationID': vac_id}


def test_fallback_classification_when_llm_is_unavailable(monkeypatch):
    def raise_error(*args, **kwargs):
        raise RuntimeError("LLM unavailable")

    monkeypatch.setattr(llm_service, "_openai_chat", raise_error)

    label = llm_service.classify_message("האם יש החזרי לידה?")
    assert label == "maternity"

    reply = llm_service.answer("האם יש החזרי לידה?", context={"phone": "0501234567"})
    assert "החזרי לידה" in reply


def test_maternity_inquiry_returns_canned_message(monkeypatch):
    _stub(monkeypatch, ('maternity',))
    # create session
    # Note: Using TestClient endpoints only; relying on existing DB fixtures
    response = client.post('/api/bot/sessions', json={'Phone': '0501234567'})
    assert response.status_code == 200
    sess = response.json()
    session_id = sess['SessionID']

    # move session to IN_PROGRESS
    v = client.post(f'/api/bot/sessions/{session_id}/verify-phone')
    assert v.status_code == 200

    r = client.post(f'/api/bot/sessions/{session_id}/answers', json={'QuestionID': 'QUESTION_INTRO', 'AnswerText': '0501234567', 'IsFinal': False})
    assert r.status_code == 200

    r = _answer(client, session_id, 'יחידנית')
    assert r.status_code == 200

    # ask about maternity refund (בשלב של שאלת השם)
    inquiry = 'האם יש החזרי לידה?'
    r2 = _answer(client, session_id, inquiry)
    assert r2.status_code == 200
    body = r2.json()
    assert body.get('inquiry') == 'maternity'
    assert 'החזרי לידה' in body.get('message')


def test_dates_and_location_inquiry(monkeypatch):
    _stub(monkeypatch)
    response = client.post('/api/bot/sessions', json={'Phone': '0501234567'})
    assert response.status_code == 200
    sess = response.json()
    session_id = sess['SessionID']
    v = client.post(f'/api/bot/sessions/{session_id}/verify-phone')
    assert v.status_code == 200

    first = client.post(f'/api/bot/sessions/{session_id}/answers', json={'QuestionID': 'QUESTION_INTRO', 'AnswerText': '0501234567', 'IsFinal': False})
    assert first.status_code == 200

    r = _answer(client, session_id, 'יחידנית')
    assert r.status_code == 200

    # "מתי החופשה?" הוא שיחה צדדית — השאלון נשאר על השאלה הנוכחית
    r = _answer(client, session_id, 'מתי החופשה?')
    assert r.status_code == 200
    body = r.json()
    assert body.get('inquiry') == 'dates'
    assert 'start_date' in body and 'end_date' in body
    assert body.get('next_question', {}).get('id') == 'QUESTION_NAME'
    assert body.get('message', '').strip()

    # "איפה תהיה החופשה?" — גם כן שיחה צדדית על אותו שלב
    r2 = _answer(client, session_id, 'איפה תהיה החופשה?')
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2.get('inquiry') == 'location'
    assert 'hotel_name' in body2
    assert body2.get('next_question', {}).get('id') == 'QUESTION_NAME'


def test_unrelated_question_guides_user_back_to_registration_flow(monkeypatch):
    _stub(monkeypatch)
    response = client.post('/api/bot/sessions', json={'Phone': '0501234567'})
    assert response.status_code == 200
    sess = response.json()
    session_id = sess['SessionID']
    v = client.post(f'/api/bot/sessions/{session_id}/verify-phone')
    assert v.status_code == 200

    first = client.post(f'/api/bot/sessions/{session_id}/answers', json={'QuestionID': 'QUESTION_INTRO', 'AnswerText': '0501234567', 'IsFinal': False})
    assert first.status_code == 200

    r = _answer(client, session_id, 'יחידנית')
    assert r.status_code == 200

    # בתחילת השיחה עומדת שאלת השם — נשלחת תשובת שם אמיתית
    r = _answer(client, session_id, 'רחל כהן')
    assert r.status_code == 200
    assert r.json().get('next_question', {}).get('id') == 'QUESTION_EMAIL'

    r = _answer(client, session_id, 'איך נבנה כוס תה?')
    assert r.status_code == 200
    body = r.json()
    # שאלה לא קשורה אינה נשמרת כתשובה — השיחה נשארת באותה שאלה
    assert body.get('message', '').strip()
    assert body.get('next_question', {}).get('id') == 'QUESTION_EMAIL'


def test_controller_uses_fallback_when_llm_response_is_empty(monkeypatch):
    monkeypatch.setattr(bot_controller, 'answer_registration_message', lambda *args, **kwargs: '')

    response = client.post('/api/bot/sessions', json={'Phone': '0501234567'})
    assert response.status_code == 200
    sess = response.json()
    session_id = sess['SessionID']

    v = client.post(f'/api/bot/sessions/{session_id}/verify-phone')
    assert v.status_code == 200

    first = client.post(f'/api/bot/sessions/{session_id}/answers', json={'QuestionID': 'QUESTION_INTRO', 'AnswerText': '0501234567', 'IsFinal': False})
    assert first.status_code == 200

    r = _answer(client, session_id, 'יחידנית')
    assert r.status_code == 200

    r = _answer(client, session_id, 'האם יש החזרי לידה?')
    assert r.status_code == 200
    body = r.json()
    assert body.get('inquiry') == 'maternity'
    assert body.get('message')
    assert 'תהליך הרישום' in body.get('message', '') or 'החזרי לידה' in body.get('message', '')
