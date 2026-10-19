"""בדיקות הרשאות: הנתיבים הפנימיים דורשים טוקן אדמין, והנתיבים הציבוריים פתוחים."""

from fastapi.testclient import TestClient

from controllers.AdminController import create_admin_token
from main import app

# לקוח רגיל, בלי הטוקן האוטומטי של ה-fixture בשם client.
anon_client = TestClient(app)


def test_internal_get_requires_admin_token():
    response = anon_client.get("/api/users/")
    assert response.status_code == 401


def test_internal_post_requires_admin_token():
    response = anon_client.post("/api/hotels/", json={})
    assert response.status_code == 401


def test_internal_delete_requires_admin_token():
    response = anon_client.delete("/api/vacations/1")
    assert response.status_code == 401


def test_invalid_token_is_rejected():
    response = anon_client.get(
        "/api/users/", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


def test_valid_token_is_accepted():
    headers = {"Authorization": f"Bearer {create_admin_token('admin')}"}
    response = anon_client.get("/api/users/", headers=headers)
    # 200 או 404 תלוי בנתוני המסד, אבל לא 401 — הטוקן התקבל.
    assert response.status_code != 401


def test_public_endpoints_stay_open():
    for path in ("/api/public/vacations", "/api/public/hotels", "/api/public/questions", "/api/health"):
        assert anon_client.get(path).status_code == 200, path


def test_bot_session_endpoint_stays_open():
    # דף ההרשמה הציבורי יוצר שיחה דרך הבוט.
    response = anon_client.post("/api/bot/sessions", json={"Phone": "0501234567"})
    assert response.status_code != 401
