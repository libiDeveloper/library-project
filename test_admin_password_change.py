import os

import pytest
from fastapi.testclient import TestClient

import controllers.AdminController as admin_controller
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    os.environ['ADMIN_PASSWORD'] = 'real-password'
    admin_controller.ACTIVE_TOKENS.clear()
    yield
    os.environ.pop('ADMIN_PASSWORD', None)


def test_change_password_endpoint_is_removed():
    """החלפת סיסמה בזמן ריצה הוסרה — הסיסמה נקבעת רק ב-ADMIN_PASSWORD."""
    token = client.post('/api/admin/login', json={'password': 'real-password'}).json()['access_token']
    response = client.post(
        '/admin/change-password',
        json={'current_password': 'real-password', 'new_password': 'new-password'},
        headers={'Authorization': f'Bearer {token}'},
    )
    assert response.status_code in (404, 405)


def test_password_from_env_still_works_after_rejected_attempt():
    client.post('/api/admin/login', json={'password': 'guess'})
    response = client.post('/api/admin/login', json={'password': 'real-password'})
    assert response.status_code == 200
