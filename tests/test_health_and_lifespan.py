"""בדיקות בריאות השרת וריצת ה-lifespan בעליית האפליקציה."""

from fastapi.testclient import TestClient

import main
from models import Permission


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_lifespan_seeds_permission_types(client):
    """בעליית השרת נוצרים שלושת סוגי ההרשאה אם הם חסרים."""
    with TestClient(main.app) as test_client:
        response = test_client.get("/api/permissions/", headers=client.headers)
        assert response.status_code == 200
        types = {row["AuthorizationType"] for row in response.json()}
    assert set(main.PERMISSION_TYPES) <= types


def test_ensure_permission_types_is_idempotent():
    """הרצה חוזרת לא יוצרת כפילויות — גם אם במסד כבר קיימות שורות הרשאה."""
    from database.dependencies import SessionLocal

    db = SessionLocal()
    try:
        before = db.query(Permission).count()
        main.ensure_permission_types()
        main.ensure_permission_types()
        db.expire_all()
        rows = db.query(Permission).all()
        types = {str(row.AuthorizationType.value) for row in rows}
    finally:
        db.close()

    # לא נוספו שורות חדשות, וכל שלושת סוגי ההרשאה קיימים
    assert len(rows) == before
    assert set(main.PERMISSION_TYPES) <= types
