import os

import pytest
from fastapi.testclient import TestClient

import controllers.AdminController as admin_controller
from main import app

client = TestClient(app)


def reset_admin_state(env_password: str | None = None):
    if env_password is None:
        os.environ.pop('ADMIN_PASSWORD', None)
    else:
        os.environ['ADMIN_PASSWORD'] = env_password
    admin_controller.ACTIVE_TOKENS.clear()


@pytest.fixture(autouse=True)
def _restore_env():
    yield
    os.environ.pop('ADMIN_PASSWORD', None)


def test_admin_login_and_dashboard_access():
    reset_admin_state('my-admin-password')
    login_response = client.post('/api/admin/login', json={'username': 'admin', 'password': 'my-admin-password'})
    assert login_response.status_code == 200
    token = login_response.json().get('access_token')
    assert token

    dashboard_response = client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {token}'})
    assert dashboard_response.status_code == 200
    body = dashboard_response.json()
    assert 'registered_count' in body
    assert 'credit_users_count' in body


def test_admin_login_rejects_wrong_password():
    reset_admin_state('real-password')
    response = client.post('/api/admin/login', json={'username': 'admin', 'password': 'wrong-password'})
    assert response.status_code == 401


def test_admin_login_fails_when_password_not_configured():
    """ללא ADMIN_PASSWORD אסור לאפשר לאף אחד להגדיר סיסמה דרך הלוגין."""
    reset_admin_state(None)
    response = client.post('/api/admin/login', json={'username': 'admin', 'password': 'attacker-password'})
    assert response.status_code == 503

    # ניסיון שני עם אותה סיסמה לא אמור לעבוד גם כן
    second = client.post('/api/admin/login', json={'username': 'admin', 'password': 'attacker-password'})
    assert second.status_code == 503


def test_admin_logout_invalidates_token():
    reset_admin_state('logout-password')
    token = client.post('/api/admin/login', json={'password': 'logout-password'}).json()['access_token']

    assert client.post('/api/admin/logout', headers={'Authorization': f'Bearer {token}'}).status_code == 200
    assert client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_expired_token_is_rejected(monkeypatch):
    reset_admin_state('ttl-password')
    monkeypatch.setenv('ADMIN_TOKEN_TTL_HOURS', '0')
    token = client.post('/api/admin/login', json={'password': 'ttl-password'}).json()['access_token']

    assert client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_admin_endpoints_require_auth():
    reset_admin_state('some-password')
    response = client.get('/api/admin/users')
    assert response.status_code == 401
