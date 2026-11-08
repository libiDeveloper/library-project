"""תשתית בדיקות משותפת.

הנתיבים הפנימיים (users, hotels, vacations וכו') מוגנים בטוקן אדמין.
בדיקות ה-API הוותיקות בודקות את הקריאה עצמה, לכן הן מקבלות TestClient
שמצרף אוטומטית טוקן אדמין לכל בקשה ל-/api/ — בלי לשנות את הבדיקות עצמן.
בדיקות ההרשאות עצמן (test_api_security.py) יוצרות לקוח רגיל, בלי הטוקן.
"""

import pytest
from fastapi.testclient import TestClient

from controllers.AdminController import create_admin_token
from main import app


@pytest.fixture
def admin_headers():
    token = create_admin_token("admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(admin_headers):
    return TestClient(app, headers=admin_headers)
